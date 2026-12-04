"""Tasks 12.2, 12.3, 12.5 and K3: the six endpoints (Requirements 14, 15.x, 16.x, 20.4)."""

from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ghostproof.backend import app as app_mod
from ghostproof.backend.app import create_app, openapi_text, remove_stale_run_dirs
from ghostproof.backend.controller import RunController
from ghostproof.engine import report as rp
from ghostproof.engine.digests import file_digest
from ghostproof.engine.registry import FixtureRegistry

ROOT = Path(__file__).resolve().parents[2]
RECORDED_BYTES = (ROOT / "evidence" / "recorded" / "payment_retry.json").read_bytes()
RECORDED = rp.parse_report(RECORDED_BYTES)
API = "/api/v1"
UUID4 = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")


class Gate:
    def __init__(self):
        self.release, self.started = threading.Event(), threading.Event()

    def __call__(self, fixture_id, *, progress_callback=None, **kw):
        self.started.set()
        assert self.release.wait(20)
        return RECORDED


def client(run_fn=None, **kw):
    c = RunController(run_fn=run_fn or (lambda *a, **k: RECORDED))
    return TestClient(create_app(controller=c, **kw), raise_server_exceptions=False), c


def wait_done(tc, run_id, timeout=60):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        st = tc.get(f"{API}/runs/{run_id}").json()
        if st["status"] != "running":
            return st
        time.sleep(0.05)
    raise AssertionError("run did not finish")


def assert_error(r, status, code):
    assert r.status_code == status
    body = r.json()
    assert set(body) >= {"error_code", "message"} and body["error_code"] == code and isinstance(body["message"], str)
    return body


# --- health, fixtures -----------------------------------------------------------------------------------
def test_health(monkeypatch):
    monkeypatch.setenv("GHOSTPROOF_SOURCE_REVISION", "abc123")
    tc, _ = client()
    r = tc.get(f"{API}/health")
    assert r.status_code == 200 and r.json() == {"version": "0.1.0", "evaluated_source_revision": "abc123"}


def test_revision_falls_back_to_render_commit(monkeypatch):
    monkeypatch.delenv("GHOSTPROOF_SOURCE_REVISION", raising=False)
    monkeypatch.setenv("RENDER_GIT_COMMIT", "deadbeef")
    assert app_mod.source_revision() == "deadbeef"
    monkeypatch.delenv("RENDER_GIT_COMMIT")
    assert app_mod.source_revision() == "unknown"


def test_fixture_list_is_sorted_and_minimal():
    tc, _ = client()
    body = tc.get(f"{API}/fixtures").json()
    assert body == [{"fixture_id": "payment_retry", "title": "Payment retry policy",
                     "description": "Synthetic payment-retry module with weak and improved test suites.",
                     "requirement_ids": ["PAY-001", "PAY-003"]}]


def test_fixture_detail_shape_and_bundled_sources():
    tc, _ = client()
    d = tc.get(f"{API}/fixtures/payment_retry").json()
    assert set(d) == {"requirements", "symbol_associations", "controlled_challenge_description",
                      "production_code_sources", "scenario_test_sources"}
    assert [r["id"] for r in d["requirements"]] == ["PAY-001", "PAY-003"]
    fx = FixtureRegistry().load_all()[0]["payment_retry"]
    assert d["production_code_sources"]["payment/retry.py"].encode() == fx.read("payment/retry.py")
    assert set(d["scenario_test_sources"]) == {"weak", "improved"}
    assert "attempt limit" in d["controlled_challenge_description"]


def test_unknown_fixture_is_404():
    tc, _ = client()
    assert_error(tc.get(f"{API}/fixtures/nope"), 404, "not_found")
    assert_error(tc.get(f"{API}/fixtures/..%2Fetc"), 404, "not_found")


# --- K3: byte-exact fixture sources ------------------------------------------------------------------------
def _fixture_with(tmp_path, prod: bytes, weak: bytes, improved: bytes):
    d = tmp_path / "demo"
    files = {"payment/m.py": prod, "tests_weak/test_w.py": weak, "tests_improved/test_i.py": improved}
    for rel, data in files.items():
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_bytes(data)
    m = {"manifest_version": 1, "fixture_id": "demo", "title": "T", "description": "D",
         "requirements": [{"id": "REQ-1", "text": "x"}], "production_files": ["payment/m.py"],
         "symbol_associations": [{"requirement_id": "REQ-1", "symbols": ["payment/m.py::f"]}],
         "scenarios": {"weak": {"test_files": ["tests_weak/test_w.py"]}, "improved": {"test_files": ["tests_improved/test_i.py"]}},
         "controlled_challenges": [{"id": "CC-1", "requirement_id": "REQ-1", "description": "d",
                                    "modification": {"file": "payment/m.py", "find": "1", "replace": "2"}}],
         "allowed_files": ["ghostproof-fixture.json", *files],
         "file_digests": {k: file_digest(v) for k, v in files.items()}}
    (d / "ghostproof-fixture.json").write_text(json.dumps(m))
    return FixtureRegistry(tmp_path)


@pytest.mark.parametrize("name,prod,weak,improved", [
    ("lf", b"def f():\n    return 1\n", b"def test_a():\n    pass\n", b"def test_b():\n    pass\n"),
    ("crlf", b"def f():\r\n    return 1\r\n", b"def test_a():\r\n    pass\r\n", b"def test_b():\r\n    pass\r\n"),
    ("no trailing newline", b"def f():\n    return 1", b"def test_a():\n    pass", b"x = 1"),
    ("mixed endings and blank trailing lines", b"def f():\r\n    return 1\n\n\n", b"# a\r\n# b\n", b"\n"),
    ("unicode", "def f():\n    return 'é€😀日本語 \u0301'\n".encode(), "# ñ\u2028 line sep\n".encode(), "x = '\U0001F680'\n".encode()),
])
def test_k3_fixture_sources_are_byte_exact(tmp_path, name, prod, weak, improved):
    tc = TestClient(create_app(controller=RunController(), registry=_fixture_with(tmp_path, prod, weak, improved)))
    r = tc.get(f"{API}/fixtures/demo")
    assert r.status_code == 200
    # Verify exact bytes after decoding the API representation, from the raw response bytes too.
    d = json.loads(r.content.decode("utf-8"))
    assert d["production_code_sources"]["payment/m.py"].encode("utf-8") == prod
    assert d["scenario_test_sources"]["weak"]["tests_weak/test_w.py"].encode("utf-8") == weak
    assert d["scenario_test_sources"]["improved"]["tests_improved/test_i.py"].encode("utf-8") == improved
    assert d == r.json()


# --- POST /runs --------------------------------------------------------------------------------------------
def test_start_run_returns_202_and_a_uuid4():
    tc, c = client()
    r = tc.post(f"{API}/runs", json={"fixture_id": "payment_retry"})
    assert r.status_code == 202 and r.json()["status"] == "running" and UUID4.match(r.json()["run_id"])
    assert c.wait_idle(10)


@pytest.mark.parametrize("body", [
    {"fixture_id": "payment_retry", "extra": 1}, {"fixture_id": "payment_retry", "timeout": 5},
    {"fixture_id": "payment_retry", "path": "/etc"}, {}, {"fixture_id": 5}, {"fixture_id": None},
    {"fixture_id": "Bad Id"}, {"fixture_id": "../x"}, {"fixture_id": "a"}, {"fixture_id": "x" * 65},
    [], "payment_retry", None,
])
def test_invalid_run_requests_are_422_and_start_nothing(body):
    tc, c = client()
    assert_error(tc.post(f"{API}/runs", json=body), 422, "validation_error")
    assert c.active_run_id is None and c.retained_terminal_count() == 0


def test_garbage_body_and_wrong_content_type_are_422():
    tc, c = client()
    assert_error(tc.post(f"{API}/runs", content=b"{not json", headers={"content-type": "application/json"}), 422, "validation_error")
    assert_error(tc.post(f"{API}/runs", content=b"fixture_id=payment_retry", headers={"content-type": "text/plain"}), 422, "validation_error")
    assert c.active_run_id is None


def test_valid_but_unknown_fixture_id_is_404():
    tc, c = client()
    assert_error(tc.post(f"{API}/runs", json={"fixture_id": "not_bundled"}), 404, "not_found")
    assert c.active_run_id is None


def test_busy_409_carries_the_active_run_id_and_status_recovers():
    g = Gate()
    tc, c = client(g)
    first = tc.post(f"{API}/runs", json={"fixture_id": "payment_retry"}).json()["run_id"]
    assert g.started.wait(5)
    r = tc.post(f"{API}/runs", json={"fixture_id": "payment_retry"})
    body = assert_error(r, 409, "busy")
    assert body["active_run_id"] == first
    assert tc.get(f"{API}/runs/{first}").json()["status"] == "running"
    g.release.set()
    assert wait_done(tc, first)["status"] == "completed"
    assert tc.post(f"{API}/runs", json={"fixture_id": "payment_retry"}).status_code in (202, 409)


def test_concurrent_posts_through_the_client_exactly_one_202():
    g = Gate()
    tc, c = client(g)
    barrier = threading.Barrier(10)
    codes: list[int] = []

    def hit():
        barrier.wait()
        codes.append(tc.post(f"{API}/runs", json={"fixture_id": "payment_retry"}).status_code)

    ts = [threading.Thread(target=hit) for _ in range(10)]
    [t.start() for t in ts]
    [t.join(20) for t in ts]
    assert sorted(codes) == [202] + [409] * 9
    g.release.set()
    assert c.wait_idle(10)


# --- status and report -----------------------------------------------------------------------------------------
def test_status_and_report_lifecycle_with_download_headers():
    tc, c = client()
    rid = tc.post(f"{API}/runs", json={"fixture_id": "payment_retry"}).json()["run_id"]
    st = wait_done(tc, rid)
    assert st == {"status": "completed", "finished_executions": 0, "planned_executions": 0}
    r = tc.get(f"{API}/runs/{rid}/report")
    assert r.status_code == 200 and r.headers["content-type"] == "application/json"
    assert r.headers["content-disposition"] == f'attachment; filename="ghostproof-report-{rid}.json"'
    assert r.content == rp.serialize(RECORDED)
    assert rp.parse_report(r.content)["evidence_hash"] == RECORDED["evidence_hash"]


def test_report_is_404_while_running():
    g = Gate()
    tc, _ = client(g)
    rid = tc.post(f"{API}/runs", json={"fixture_id": "payment_retry"}).json()["run_id"]
    g.started.wait(5)
    assert_error(tc.get(f"{API}/runs/{rid}/report"), 404, "not_found")
    g.release.set()


def test_failed_run_status_carries_reason_and_error_code():
    from ghostproof.engine.markers import RunFailure

    def boom(*a, **k):
        raise RunFailure("baseline_collection_error", "baseline collection error")

    tc, _ = client(boom)
    rid = tc.post(f"{API}/runs", json={"fixture_id": "payment_retry"}).json()["run_id"]
    st = wait_done(tc, rid)
    assert st == {"status": "failed", "finished_executions": 0, "planned_executions": 0,
                  "reason": "baseline collection error", "error_code": "baseline_collection_error"}
    assert_error(tc.get(f"{API}/runs/{rid}/report"), 404, "not_found")


@pytest.mark.parametrize("path", ["runs/not-a-uuid", "runs/123", "runs/" + "A" * 36, "runs/00000000-0000-1000-8000-000000000000"])
def test_bad_run_id_pattern_is_422(path):
    tc, _ = client()
    assert_error(tc.get(f"{API}/{path}"), 422, "validation_error")
    assert_error(tc.get(f"{API}/{path}/report"), 422, "validation_error")


def test_unknown_or_discarded_run_is_404():
    tc, _ = client()
    rid = "11111111-1111-4111-8111-111111111111"
    assert_error(tc.get(f"{API}/runs/{rid}"), 404, "not_found")
    assert_error(tc.get(f"{API}/runs/{rid}/report"), 404, "not_found")


def test_discarded_report_returns_404_after_retention_eviction():
    c = RunController(run_fn=lambda *a, **k: RECORDED, max_retained=2)
    tc = TestClient(create_app(controller=c), raise_server_exceptions=False)
    ids = []
    for _ in range(3):
        ids.append(tc.post(f"{API}/runs", json={"fixture_id": "payment_retry"}).json()["run_id"])
        assert c.wait_idle(10)
    assert_error(tc.get(f"{API}/runs/{ids[0]}"), 404, "not_found")
    assert tc.get(f"{API}/runs/{ids[2]}/report").status_code == 200


# --- surface area, errors, CORS -----------------------------------------------------------------------------------
def test_exactly_the_six_operations_are_exposed():
    app = create_app(controller=RunController())
    ops = sorted((m, r.path) for r in app.routes for m in getattr(r, "methods", ()) if m not in ("HEAD", "OPTIONS"))
    assert ops == sorted([("GET", f"{API}/health"), ("GET", f"{API}/fixtures"), ("GET", f"{API}/fixtures/{{fixture_id}}"),
                          ("POST", f"{API}/runs"), ("GET", f"{API}/runs/{{run_id}}"), ("GET", f"{API}/runs/{{run_id}}/report")])


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect", "/", "/health", f"{API}/nothing"])
def test_no_documentation_or_extra_routes(path):
    tc, _ = client()
    assert_error(tc.get(path), 404, "not_found")


def test_wrong_method_is_405_with_error_body():
    tc, _ = client()
    r = tc.delete(f"{API}/runs")
    body = assert_error(r, 405, "method_not_allowed")
    assert tc.get(f"{API}/runs").status_code == 405 and tc.post(f"{API}/health").status_code == 405


def test_unexpected_errors_are_500_internal_error_without_details():
    c = RunController()
    app = create_app(controller=c)
    c.status = lambda rid: (_ for _ in ()).throw(RuntimeError("/private/path secret"))  # type: ignore[assignment]
    r = TestClient(app, raise_server_exceptions=False).get(f"{API}/runs/11111111-1111-4111-8111-111111111111")
    body = assert_error(r, 500, "internal_error")
    assert "secret" not in json.dumps(body) and "/private" not in json.dumps(body)


def test_cors_allows_only_configured_origins_and_never_wildcard(monkeypatch):
    good, evil = "https://good.example", "https://evil.example"
    monkeypatch.setenv("GHOSTPROOF_ALLOWED_ORIGINS", f"{good},*")
    tc = TestClient(create_app(controller=RunController()), raise_server_exceptions=False)
    r = tc.get(f"{API}/health", headers={"Origin": good})
    assert r.headers["access-control-allow-origin"] == good and "access-control-allow-credentials" not in r.headers
    assert "access-control-allow-origin" not in tc.get(f"{API}/health", headers={"Origin": evil}).headers
    pre = tc.options(f"{API}/runs", headers={"Origin": good, "Access-Control-Request-Method": "POST"})
    assert pre.status_code == 200 and pre.headers["access-control-allow-origin"] == good
    bad = tc.options(f"{API}/runs", headers={"Origin": evil, "Access-Control-Request-Method": "POST"})
    assert bad.status_code == 400 and "access-control-allow-origin" not in bad.headers


def test_cors_default_allows_nothing(monkeypatch):
    monkeypatch.delenv("GHOSTPROOF_ALLOWED_ORIGINS", raising=False)
    tc = TestClient(create_app(controller=RunController()))
    assert "access-control-allow-origin" not in tc.get(f"{API}/health", headers={"Origin": "https://x.example"}).headers


def test_report_download_exposes_content_disposition_to_allowed_origin():
    c = RunController(run_fn=lambda *a, **k: RECORDED)
    tc = TestClient(create_app(controller=c, origins=["https://good.example"]))
    rid = tc.post(f"{API}/runs", json={"fixture_id": "payment_retry"}).json()["run_id"]
    c.wait_idle(10)
    r = tc.get(f"{API}/runs/{rid}/report", headers={"Origin": "https://good.example"})
    assert "content-disposition" in r.headers["access-control-expose-headers"].lower()


# --- startup cleanup, contract ------------------------------------------------------------------------------------
def test_stale_gp_directories_are_removed_at_startup(tmp_path, monkeypatch):
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    (tmp_path / "gp-stale1" / "work").mkdir(parents=True)
    (tmp_path / "gp-stale2").mkdir()
    (tmp_path / "keep-me").mkdir()
    (tmp_path / "gp-file").write_text("not a directory")
    with TestClient(create_app(controller=RunController(), cleanup_stale=True)):
        pass
    assert sorted(p.name for p in tmp_path.iterdir()) == ["gp-file", "keep-me"]
    assert remove_stale_run_dirs(str(tmp_path)) == 0


def test_committed_openapi_document_is_not_stale():
    assert (ROOT / "contracts" / "openapi.json").read_text(encoding="utf-8") == openapi_text()
    doc = json.loads(openapi_text())
    assert sorted(doc["paths"]) == sorted([f"{API}/health", f"{API}/fixtures", f"{API}/fixtures/{{fixture_id}}",
                                           f"{API}/runs", f"{API}/runs/{{run_id}}", f"{API}/runs/{{run_id}}/report"])


# --- full Run through the real engine (Task 12.2 'Done when') -----------------------------------------------------
def test_full_real_run_completes_downloads_and_matches_the_recorded_report():
    c = RunController(evaluated_source_revision="0" * 40, environment_label="hosted")
    tc = TestClient(create_app(controller=c), raise_server_exceptions=False)
    rid = tc.post(f"{API}/runs", json={"fixture_id": "payment_retry"}).json()["run_id"]
    st = wait_done(tc, rid, timeout=120)
    assert st["status"] == "completed" and st["finished_executions"] == st["planned_executions"] == 22
    live = rp.parse_report(tc.get(f"{API}/runs/{rid}/report").content)
    assert live["run_metadata"]["evidence_source"] == "live"
    assert live["run_metadata"]["provenance"]["environment_label"] == "hosted"
    verdict, paths = rp.compare_reports(live, RECORDED)
    assert (verdict, paths) == ("identical", [])      # hosted-path Report equals the Recorded_Report payload
    assert live["evidence_hash"] == RECORDED["evidence_hash"]


def test_trailing_slash_variants_are_structured_404s_not_redirects():
    tc, _ = client()
    for path in (f"{API}/runs/", f"{API}/health/", f"{API}/fixtures/"):
        r = tc.get(path, follow_redirects=False)
        assert r.status_code in (404, 405) and "error_code" in r.json(), path


def test_method_not_allowed_is_structured_on_every_known_path():
    tc, _ = client()
    cases = [("delete", f"{API}/health"), ("post", f"{API}/fixtures"), ("put", f"{API}/fixtures/payment_retry"),
             ("get", f"{API}/runs"), ("post", f"{API}/runs/11111111-1111-4111-8111-111111111111"),
             ("delete", f"{API}/runs/11111111-1111-4111-8111-111111111111/report")]
    for method, path in cases:
        r = getattr(tc, method)(path)
        body = assert_error(r, 405, "method_not_allowed")
        assert r.headers["allow"] == "GET, POST, OPTIONS" and set(body) == {"error_code", "message"}
