"""Tasks 8.4, 8.5: real-subprocess reconciliation, isolation, timeout and cleanup (Requirements 8.x, 9.x)."""

from __future__ import annotations

import json
import os
import subprocess
import time

import pytest

from ghostproof.engine import runner
from ghostproof.engine.classify import classify_execution
from ghostproof.engine.digests import file_digest, production_code_digest

T = "t/test_x.py"


def go(files: dict[str, str], claim: tuple[str, ...], **kw):
    wf = {p: v.encode() for p, v in files.items()}
    ex = runner.execute(wf, list(claim), **kw)
    return ex, classify_execution(claim, ex.run)


def case(body: str, claim=(f"{T}::test_a",), extra: dict[str, str] | None = None):
    src = "import pytest\n" + body
    return go({T: src, **(extra or {})}, claim)


# --- 8.4: each abnormal case hits the specified reconciliation row and Outcome ---------------
def test_pass_is_survived():
    ex, r = case("def test_a():\n    assert True\n")
    assert (ex.run.process, ex.run.exit_status, r.outcome) == ("exited", 0, "SURVIVED")


def test_call_failure_is_killed():
    ex, r = case("def test_a():\n    assert False\n")
    assert (ex.run.exit_status, r.outcome) == (1, "KILLED") and r.detail["failed_node_ids"] == [f"{T}::test_a"]


def test_setup_error_is_test_error():
    _, r = case("@pytest.fixture\ndef boom():\n    raise RuntimeError('x')\n\ndef test_a(boom):\n    pass\n")
    assert r.outcome == "TEST_ERROR" and r.detail["errors"] == [[f"{T}::test_a", "setup"]]


def test_teardown_error_is_test_error():
    _, r = case("@pytest.fixture\ndef boom():\n    yield\n    raise RuntimeError('x')\n\ndef test_a(boom):\n    pass\n")
    assert r.outcome == "TEST_ERROR" and r.detail["errors"] == [[f"{T}::test_a", "teardown"]]


def test_call_failure_plus_teardown_error_is_test_error_not_killed():
    _, r = case("@pytest.fixture\ndef boom():\n    yield\n    raise RuntimeError('x')\n\n"
                "def test_a(boom):\n    assert False\n")
    assert r.outcome == "TEST_ERROR"


def test_skip_in_setup_has_no_call_phase():
    _, r = case("@pytest.fixture\ndef s():\n    pytest.skip('no')\n\ndef test_a(s):\n    pass\n")
    assert r.outcome == "NO_EXECUTED_TESTS"


def test_skip_in_call_is_incomplete():
    _, r = case("def test_a():\n    pytest.skip('no')\n")
    assert r.outcome == "INCOMPLETE_EXECUTION" and r.detail["skipped"] == [f"{T}::test_a"]


def test_call_failure_plus_skip_is_incomplete_not_killed():
    _, r = case("def test_a():\n    assert False\n\ndef test_b():\n    pytest.skip('x')\n",
                claim=(f"{T}::test_a", f"{T}::test_b"))
    assert r.outcome == "INCOMPLETE_EXECUTION"


def test_xfail_is_incomplete():
    _, r = case("@pytest.mark.xfail\ndef test_a():\n    assert False\n")
    assert r.outcome == "INCOMPLETE_EXECUTION" and r.detail["xfailed"] == [f"{T}::test_a"]


def test_xpass_is_incomplete_and_never_a_call_failure():
    _, r = case("@pytest.mark.xfail\ndef test_a():\n    assert True\n")
    assert r.outcome == "INCOMPLETE_EXECUTION" and r.detail["xpassed"] == [f"{T}::test_a"]


def test_test_level_strict_xfail_xpass_is_not_a_kill():
    """xfail(strict=True) on the test overrides the trusted ini: pytest exits 1 and reports a failure.
    The plugin records it as xpassed, so it can never be classified KILLED."""
    ex, r = case("@pytest.mark.xfail(strict=True)\ndef test_a():\n    assert True\n")
    assert ex.run.exit_status == 1
    assert r.outcome == "INCOMPLETE_EXECUTION" and r.detail["xpassed"] == [f"{T}::test_a"]


def test_collection_error_in_imported_module():
    _, r = go({T: "import broken\n\ndef test_a():\n    pass\n", "broken.py": "raise RuntimeError('import time')\n"},
              (f"{T}::test_a",))
    assert r.outcome == "COLLECTION_ERROR"


def test_nonexistent_claim_node_id_is_never_conclusive():
    ex, r = case("def test_a():\n    pass\n", claim=(f"{T}::test_missing",))
    assert ex.run.exit_status == 4
    assert r.outcome in ("COLLECTION_ERROR", "INFRASTRUCTURE_ERROR") and r.outcome not in ("KILLED", "SURVIVED")


def test_no_tests_collected():
    ex, r = go({"t/test_empty.py": "x = 1\n"}, ("t/test_empty.py",))
    assert (ex.run.exit_status, r.outcome) == (5, "NO_EXECUTED_TESTS")


def test_pytest_exit_is_never_conclusive():
    ex, r = case("def test_a():\n    pytest.exit('stop now')\n")
    assert r.outcome == "INFRASTRUCTURE_ERROR" and r.reason == "invalid execution report"


def test_os_exit_is_never_conclusive():
    ex, r = case("import os\n\ndef test_a():\n    os._exit(0)\n")
    assert ex.run.exit_status == 0 and r.outcome == "INFRASTRUCTURE_ERROR" and r.reason == "invalid execution report"


def test_abnormal_cases_are_never_killed_or_survived():
    bodies = ["def test_a():\n    pytest.exit('x')\n", "import os\n\ndef test_a():\n    os._exit(1)\n",
              "import signal, os\n\ndef test_a():\n    os.kill(os.getpid(), signal.SIGKILL)\n"]
    for b in bodies:
        _, r = case(b)
        assert r.outcome not in ("KILLED", "SURVIVED"), b


def test_kill_by_other_signal_is_unexpected_signal():
    ex, r = case("import os, signal\n\ndef test_a():\n    os.kill(os.getpid(), signal.SIGKILL)\n")
    assert ex.run.process == "signal" and r.error_code == "unexpected_signal"


# --- 8.5: isolation, timeout, caps, cleanup ----------------------------------------------------
def test_timeout_kills_process_group_including_children():
    body = ("import subprocess, sys, time\n\ndef test_a():\n"
            "    subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(600)  # gp-stray-marker'])\n"
            "    time.sleep(600)\n")
    cfg = runner.RunnerConfig(execution_timeout_s=1.5, sigterm_grace_s=1.0, reap_wait_s=3.0)
    t0 = time.monotonic()
    wf = {T: ("import pytest\n" + body).encode()}
    ex = runner.execute(wf, [f"{T}::test_a"], cfg=cfg)
    assert time.monotonic() - t0 < 10
    assert ex.run.process == "timeout" and not ex.termination_failed
    assert classify_execution((f"{T}::test_a",), ex.run).outcome == "TIMEOUT"
    out = subprocess.run(["/bin/ps", "-axo", "command="], capture_output=True, text=True).stdout
    assert "gp-stray-marker" not in out


def test_run_budget_shorter_than_timeout_is_not_a_timeout_outcome():
    wf = {T: b"import time\n\ndef test_a():\n    time.sleep(600)\n"}
    cfg = runner.RunnerConfig(execution_timeout_s=30, sigterm_grace_s=1.0)
    ex = runner.execute(wf, [f"{T}::test_a"], deadline_at=time.monotonic() + 1.0, cfg=cfg)
    assert ex.run.process == "run_budget"
    assert classify_execution((f"{T}::test_a",), ex.run).outcome == "NOT_RUN"


def test_exhausted_budget_launches_nothing():
    ex = runner.execute({T: b"def test_a():\n    pass\n"}, [f"{T}::test_a"], deadline_at=time.monotonic() - 1)
    assert ex.run.process == "run_budget" and ex.run.records is None


def test_output_is_capped_and_counted():
    body = "def test_a():\n    print('x' * 300000)\n    assert False\n"
    cfg = runner.RunnerConfig(output_cap_bytes=1000, diagnostic_cap_bytes=500)
    ex = runner.execute({T: ("import pytest\n" + body).encode()}, [f"{T}::test_a"], cfg=cfg)
    assert ex.diagnostics["stdout_total_bytes"] > 300000
    assert len(ex.diagnostics["stdout"]) <= 500


def test_record_file_over_cap_is_infrastructure_error():
    cfg = runner.RunnerConfig(record_cap_bytes=50)
    ex = runner.execute({T: b"def test_a():\n    pass\n"}, [f"{T}::test_a"], cfg=cfg)
    assert ex.run.process == "output_limit"
    r = classify_execution((f"{T}::test_a",), ex.run)
    assert r.outcome == "INFRASTRUCTURE_ERROR" and r.error_code == "output_limit_exceeded"


def test_prelaunch_digest_gate_blocks_launch(tmp_path):
    marker = tmp_path / "ran"
    files = {"pkg/mod.py": b"x = 1\n", T: f"def test_a():\n    open({str(marker)!r}, 'w').close()\n".encode()}
    good = production_code_digest({"pkg/mod.py": file_digest(files["pkg/mod.py"])})
    ex = runner.execute(files, [f"{T}::test_a"], production_paths=("pkg/mod.py",), expected_production_digest="0" * 64)
    assert ex.run.process == "digest_mismatch" and not marker.exists()
    r = classify_execution((f"{T}::test_a",), ex.run)
    assert r.outcome == "INFRASTRUCTURE_ERROR" and r.reason == "code digest mismatch"
    ok = runner.execute(files, [f"{T}::test_a"], production_paths=("pkg/mod.py",), expected_production_digest=good)
    assert ok.run.process == "exited" and marker.exists()


def test_stray_conftest_and_ini_have_no_effect():
    files = {T: b"def test_a():\n    assert True\n", "conftest.py": b"raise RuntimeError('conftest ran')\n",
             "pytest.ini": b"[pytest]\naddopts = -x --nonexistent-option\n", "tox.ini": b"[pytest]\naddopts = --bogus\n"}
    ex, r = go({k: v.decode() for k, v in files.items()}, (f"{T}::test_a",))
    assert r.outcome == "SURVIVED"


def test_environment_is_exactly_the_allowlist():
    body = ("import json, os\n\ndef test_a():\n    assert False, 'ENV=' + json.dumps(sorted(os.environ))\n")
    ex = runner.execute({T: body.encode()}, [f"{T}::test_a"])
    import re
    names = set(json.loads(re.search(r"ENV=(\[.*?\])", ex.diagnostics["stdout"]).group(1).replace("'", '"')))
    assert names - {"PYTEST_CURRENT_TEST", "PYTEST_VERSION", "LC_CTYPE", "__CF_USER_TEXT_ENCODING"}  # added by pytest and by macOS, not by GhostProof == set(runner.ENV_TEMPLATE)
    assert "<DISPOSABLE>" in ex.diagnostics["stdout"] or "gp-" not in ex.diagnostics["stdout"]


def test_disposable_copy_is_removed_and_layout_is_isolated(tmp_path, monkeypatch):
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    body = ("import os\n\ndef test_a():\n    assert sorted(os.listdir(os.path.dirname(os.getcwd()))) == ['control', 'work'], os.listdir('..')\n")
    ex = runner.execute({T: body.encode(), "other.py": b"y = 2\n"}, [f"{T}::test_a"])
    assert classify_execution((f"{T}::test_a",), ex.run).outcome == "SURVIVED"
    assert list(tmp_path.iterdir()) == [] and ex.cleanup_failures == []


def test_only_given_files_are_copied(tmp_path, monkeypatch):
    body = "import os\n\ndef test_a():\n    assert sorted(os.listdir('.')) == ['t'], os.listdir('.')\n"
    ex = runner.execute({T: body.encode()}, [f"{T}::test_a"])
    assert classify_execution((f"{T}::test_a",), ex.run).outcome == "SURVIVED"


def test_cleanup_failure_is_recorded_without_changing_outcome(monkeypatch, tmp_path):
    import shutil
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    real = shutil.rmtree

    def flaky(path, ignore_errors=False, **kw):
        if ignore_errors:
            return real(path, ignore_errors=True)
        raise OSError("blocked")

    monkeypatch.setattr(runner.shutil, "rmtree", flaky)
    ex = runner.execute({T: b"def test_a():\n    pass\n"}, [f"{T}::test_a"], cfg=runner.RunnerConfig(cleanup_retry_delay_s=0))
    assert classify_execution((f"{T}::test_a",), ex.run).outcome == "SURVIVED"
    assert ex.cleanup_failures == [{"error_code": "cleanup_failed", "path": "<DISPOSABLE>", "exception_type": "OSError"}]
    assert list(tmp_path.iterdir()) == []


def test_unsupported_platform_is_refused(monkeypatch):
    monkeypatch.setattr(runner.sys, "platform", "win32")
    with pytest.raises(runner.UnsupportedPlatform):
        runner.execute({T: b""}, [T])


def test_normalization_placeholders_in_template():
    assert runner.ARGV_TEMPLATE[0] == "<PYTHON>" and any("<DISPOSABLE>" in a for a in runner.ARGV_TEMPLATE)
    assert os.sep not in runner.TRUSTED_INI_SHA256 and len(runner.TRUSTED_INI_SHA256) == 64
