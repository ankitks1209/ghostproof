"""Local tests for the Gate A probe backend (task 1.6; Requirements 19.2, 8.7, 8.8, 14.5)."""

from __future__ import annotations

import importlib
import io
import os
import signal
import subprocess
import sys
import threading
import time

import pytest
from fastapi.testclient import TestClient

import probe.app as probe_app

EVIL = "https://evil.example"
GOOD = "https://good.example"


@pytest.fixture
def m():
    return probe_app


@pytest.fixture
def client(m):
    return TestClient(m.app)


@pytest.fixture
def tmproot(tmp_path, monkeypatch):
    """Route the probe's mkdtemp into an otherwise empty directory we can inspect."""
    root = tmp_path / "probe-tmp"
    root.mkdir()
    monkeypatch.setattr("tempfile.tempdir", str(root))
    return root


@pytest.fixture
def fast(m, monkeypatch):
    monkeypatch.setattr(m, "PROBE_TIMEOUT_S", 1.0)


def _stray_probe_processes(root) -> list[str]:
    """Probe processes whose command line points into this test's private temp root.

    Scoped to `root` so other probe instances on the host (e.g. a concurrent local
    gate run) are not mistaken for strays."""
    out = subprocess.run(["/bin/ps", "-axo", "pid=,command="], capture_output=True, text=True, check=True).stdout
    return [ln for ln in out.splitlines() if str(root) in ln]


def _wait_no_strays(root, timeout: float = 3.0) -> list[str]:
    deadline = time.monotonic() + timeout
    while True:
        strays = _stray_probe_processes(root)
        if not strays or time.monotonic() > deadline:
            return strays
        time.sleep(0.1)


# 1 ---------------------------------------------------------------------------
def test_pass_probe(client, tmproot):
    r = client.post("/probe/pass")
    assert r.status_code == 200
    body = r.json()
    assert body["outcome"] == "pass" and body["exit_code"] == 0
    assert body["as_expected"] is True and body["timed_out"] is False
    assert body["termination"] == "not_needed"


# 2 ---------------------------------------------------------------------------
def test_fail_probe_is_distinct_from_error(client, tmproot):
    body = client.post("/probe/fail").json()
    assert body["outcome"] == "fail"
    assert body["exit_code"] == 1
    assert body["outcome"] != "error" and body["as_expected"] is True
    assert body["timed_out"] is False


# 3 + 4 (timeout) --------------------------------------------------------------
def test_timeout_probe_kills_group_and_cleans(client, m, fast, tmproot):
    t0 = time.monotonic()
    body = client.post("/probe/timeout").json()
    wall = time.monotonic() - t0
    assert body["outcome"] == "timeout" and body["timed_out"] is True
    assert body["termination"] in ("sigterm", "sigkill")
    assert body["child_reaped"] is True and body["process_group_gone"] is True
    assert 1.0 <= body["elapsed_s"] < 1.0 + m.SIGTERM_GRACE_S + 1.5
    assert wall < 10  # far below the 60 s sleep
    assert _wait_no_strays(tmproot) == []
    assert body["temp_dir_removed"] is True
    assert list(tmproot.iterdir()) == []


# 4 (pass, fail) ---------------------------------------------------------------
@pytest.mark.parametrize("kind", ["pass", "fail"])
def test_temp_cleanup_after_pass_and_fail(client, tmproot, kind):
    body = client.post(f"/probe/{kind}").json()
    assert body["temp_dir_removed"] is True
    assert list(tmproot.iterdir()) == []
    assert _stray_probe_processes(tmproot) == []


# 5 ---------------------------------------------------------------------------
def test_cleanup_and_slot_release_when_launch_raises(m, tmproot, monkeypatch):
    c = TestClient(m.app, raise_server_exceptions=False)

    def boom(*a, **k):
        raise OSError("injected launch failure")

    with monkeypatch.context() as mp:
        mp.setattr(m.subprocess, "Popen", boom)
        r = c.post("/probe/pass")
    assert r.status_code == 500
    assert list(tmproot.iterdir()) == []
    assert not m._slot.locked()
    follow = c.post("/probe/pass")
    assert follow.status_code == 200 and follow.json()["outcome"] == "pass"


def test_cleanup_kills_running_child_when_error_after_launch(m, fast, tmproot, monkeypatch):
    c = TestClient(m.app, raise_server_exceptions=False)

    class Broken:
        def __init__(self, *a, **k):
            raise RuntimeError("injected capture failure")

    with monkeypatch.context() as mp:
        mp.setattr(m, "_Capture", Broken)
        r = c.post("/probe/timeout")  # child (sleeping) is already running here
    assert r.status_code == 500
    assert _wait_no_strays(tmproot) == []
    assert list(tmproot.iterdir()) == []
    assert not m._slot.locked()
    assert c.post("/probe/pass").status_code == 200


# 6 ---------------------------------------------------------------------------
def test_concurrent_request_rejected_then_slot_released(m, fast, tmproot):
    holder: dict = {}

    def first():
        holder["r"] = TestClient(m.app).post("/probe/timeout")

    th = threading.Thread(target=first)
    th.start()
    try:
        c = TestClient(m.app)
        deadline = time.monotonic() + 5
        while not c.get("/health").json()["busy"]:
            assert time.monotonic() < deadline, "first request never became active"
            time.sleep(0.02)
        second = c.post("/probe/pass")
        assert second.status_code == 409
        assert second.json() == {"detail": {"error": "busy"}}
    finally:
        th.join(timeout=20)
    assert not th.is_alive()
    assert holder["r"].status_code == 200 and holder["r"].json()["outcome"] == "timeout"
    assert c.get("/health").json()["busy"] is False
    third = c.post("/probe/pass")
    assert third.status_code == 200 and third.json()["outcome"] == "pass"


# 7 ---------------------------------------------------------------------------
def test_sigkill_escalation_for_sigterm_ignoring_child(m, monkeypatch):
    monkeypatch.setattr(m, "SIGTERM_GRACE_S", 0.5)
    script = (
        "import signal,sys,time\n"
        "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
        "print('ready', flush=True)\n"
        "time.sleep(60)\n"
    )
    proc = subprocess.Popen(
        [sys.executable, "-c", script], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        assert proc.stdout.readline().strip() == b"ready"
        t0 = time.monotonic()
        code, how = m._terminate_group(proc, proc.pid)
        assert how == "sigkill"
        assert code == -signal.SIGKILL
        assert 0.5 <= time.monotonic() - t0 < 5
        assert not m._pgroup_alive(proc.pid)
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
        proc.stdout.close()


def test_sigterm_path_for_normal_child(m):
    proc = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(60)"], stdin=subprocess.DEVNULL,
        start_new_session=True,
    )
    code, how = m._terminate_group(proc, proc.pid)
    assert how == "sigterm" and code == -signal.SIGTERM
    assert not m._pgroup_alive(proc.pid)


# 8 ---------------------------------------------------------------------------
@pytest.fixture
def reload_app(m, monkeypatch):
    def _load(env: str | None) -> TestClient:
        if env is None:
            monkeypatch.delenv("GHOSTPROOF_ALLOWED_ORIGINS", raising=False)
        else:
            monkeypatch.setenv("GHOSTPROOF_ALLOWED_ORIGINS", env)
        mod = importlib.reload(m)
        return TestClient(mod.app)

    yield _load
    monkeypatch.delenv("GHOSTPROOF_ALLOWED_ORIGINS", raising=False)
    importlib.reload(m)


def _preflight(c: TestClient, origin: str):
    return c.options(
        "/probe/pass",
        headers={"Origin": origin, "Access-Control-Request-Method": "POST"},
    )


def test_cors_allowed_origin_echoed(reload_app):
    c = reload_app(f"{GOOD}, https://other.example")
    r = c.get("/health", headers={"Origin": GOOD})
    assert r.headers.get("access-control-allow-origin") == GOOD
    pre = _preflight(c, GOOD)
    assert pre.status_code == 200
    assert pre.headers.get("access-control-allow-origin") == GOOD
    assert "access-control-allow-credentials" not in pre.headers


def test_cors_unlisted_origin_rejected(reload_app):
    c = reload_app(GOOD)
    r = c.get("/health", headers={"Origin": EVIL})
    assert "access-control-allow-origin" not in r.headers
    pre = _preflight(c, EVIL)
    assert pre.status_code == 400
    assert "access-control-allow-origin" not in pre.headers


def test_cors_wildcard_not_honored(reload_app):
    c = reload_app("*")
    r = c.get("/health", headers={"Origin": EVIL})
    assert "access-control-allow-origin" not in r.headers
    assert _preflight(c, EVIL).status_code == 400
    c = reload_app(f"{GOOD},*")
    assert c.get("/health", headers={"Origin": GOOD}).headers["access-control-allow-origin"] == GOOD
    assert "access-control-allow-origin" not in c.get("/health", headers={"Origin": EVIL}).headers


def test_cors_default_allows_nothing(reload_app):
    c = reload_app(None)
    assert c.get("/probe/info").json()["cors_allowed_origins"] == []
    assert "access-control-allow-origin" not in c.get("/health", headers={"Origin": GOOD}).headers
    assert _preflight(c, GOOD).status_code == 400


# 9 ---------------------------------------------------------------------------
def test_query_and_body_are_ignored(client, tmproot):
    r = client.post(
        "/probe/pass?cmd=touch%20/tmp/gp-pwned&path=/etc/passwd&timeout=999",
        json={"cmd": "touch /tmp/gp-pwned", "argv": ["sh"], "fixture": "../../etc/passwd"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["probe"] == "pass" and body["outcome"] == "pass"
    assert body["argv_template"][-1] == "test_probe_pass.py"
    assert not any("pwned" in a or "passwd" in a for a in body["argv_template"])
    assert not os.path.exists("/tmp/gp-pwned")
    assert client.get("/health?cmd=x").json()["status"] == "ok"


def test_unknown_probe_404_and_wrong_method_405(client):
    assert client.post("/probe/nope").status_code == 404
    assert client.post("/probe/../etc/passwd").status_code == 404
    assert client.get("/probe/pass").status_code == 405
    assert client.get("/probe/timeout").status_code == 405
    assert client.post("/health").status_code == 405
    assert client.delete("/probe/fail").status_code == 405


# 10 --------------------------------------------------------------------------
def test_memory_fields_are_honest(client, tmproot):
    mem = client.post("/probe/pass").json()["memory"]
    assert mem["aggregate_peak_memory_measured"] is False
    assert "child_maxrss_cumulative_bytes" in mem
    assert "own_process_peak_rss_bytes" in mem
    assert "own_process_rss_bytes" in mem
    # Only the "not measured" flag/note may carry the word aggregate.
    assert {k for k in mem if "aggregate" in k} == {
        "aggregate_peak_memory_measured", "aggregate_peak_memory_note",
    }
    assert "NOT" in mem["child_maxrss_note"]
    info_mem = client.get("/probe/info").json()["memory"]
    assert info_mem["aggregate_peak_memory_measured"] is False


# 11 --------------------------------------------------------------------------
def test_capture_truncates_at_cap(m, monkeypatch):
    monkeypatch.setattr(m, "OUTPUT_CAP_BYTES", 100)
    cap = m._Capture(io.BytesIO(b"x" * 10_000))
    cap.run()
    res = cap.result()
    assert len(res["text"]) == 100
    assert res["total_bytes"] == 10_000 and res["truncated"] is True
    small = m._Capture(io.BytesIO(b"abc"))
    small.run()
    assert small.result() == {"text": "abc", "total_bytes": 3, "truncated": False}


def test_live_output_is_bounded(client, m, monkeypatch, tmproot):
    assert m.OUTPUT_CAP_BYTES == 8 * 1024
    monkeypatch.setattr(m, "OUTPUT_CAP_BYTES", 50)
    body = client.post("/probe/fail").json()
    out = body["stdout"]
    assert len(out["text"].encode()) <= 50
    assert out["truncated"] is True and out["total_bytes"] > 50
