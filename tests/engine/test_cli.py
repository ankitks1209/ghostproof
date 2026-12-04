"""Tasks 10.1, 10.2: CLI (Requirements 12.1 to 12.6, 13.3, 13.6)."""

from __future__ import annotations

import copy

import pytest

from ghostproof import cli
from ghostproof.engine import canonical, report as rp


def write(path, rep):
    path.write_bytes(canonical.encode(rep))
    return str(path)


def rehash(rep):
    rep["evidence_hash"] = rp.evidence_hash(rep["evidence_payload"])
    return rep


def test_run_writes_canonical_report_and_compare_with_itself_is_identical(tmp_path, capsys):
    out = tmp_path / "r.json"
    assert cli.main(["run", "payment_retry", "--out", str(out)]) == 0
    rep = rp.parse_report(out.read_bytes())
    assert out.read_bytes() == canonical.encode(rep)
    assert rep["run_metadata"]["provenance"]["environment_label"] == "local"
    capsys.readouterr()
    assert cli.main(["compare", str(out), str(out)]) == 0
    assert capsys.readouterr().out.strip() == "identical"


def test_unknown_fixture_exits_2_and_lists_valid_ids(tmp_path, capsys):
    assert cli.main(["run", "nope", "--out", str(tmp_path / "x.json")]) == 2
    err = capsys.readouterr().err
    assert "payment_retry" in err and not (tmp_path / "x.json").exists()


@pytest.mark.parametrize("argv", [
    [], ["run"], ["run", "payment_retry"], ["compare", "a"],
    ["run", "payment_retry", "--out", "x", "--fixture-dir", "/tmp"],
    ["run", "payment_retry", "--out", "x", "--timeout", "5"],
    ["run", "payment_retry", "--out", "x", "--environment-label", "prod"],
    ["bogus"],
])
def test_usage_errors_exit_2_and_accept_no_other_parameters(argv):
    assert cli.main(argv) == 2


def test_environment_label_is_metadata_only(tmp_path):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    assert cli.main(["run", "payment_retry", "--out", str(a), "--environment-label", "local"]) == 0
    assert cli.main(["run", "payment_retry", "--out", str(b), "--environment-label", "ci"]) == 0
    ra, rb = rp.parse_report(a.read_bytes()), rp.parse_report(b.read_bytes())
    assert ra["run_metadata"]["provenance"]["environment_label"] != rb["run_metadata"]["provenance"]["environment_label"]
    assert ra["evidence_hash"] == rb["evidence_hash"]


def test_compare_ignores_metadata_only_differences(tmp_path, real_report, capsys):
    other = copy.deepcopy(real_report)
    other["run_metadata"].update(run_id="another", evidence_source="recorded", finished_at="later")
    assert cli.main(["compare", write(tmp_path / "a.json", real_report), write(tmp_path / "b.json", other)]) == 0
    assert capsys.readouterr().out.strip() == "identical"


def test_compare_different_prints_paths(tmp_path, real_report, capsys):
    other = copy.deepcopy(real_report)
    ev = other["evidence_payload"]["scenarios"]["weak"]["requirements"]["PAY-003"]
    cid = next(iter(ev["challenge_results"]))
    ev["challenge_results"][cid] = {**ev["challenge_results"][cid], "outcome": "KILLED"}
    ev["summary"]["incomplete_analysis"] = ev["summary"]["incomplete_analysis"]
    rehash(other)
    assert cli.main(["compare", write(tmp_path / "a.json", real_report), write(tmp_path / "b.json", other)]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "different" and any("challenge_results" in l for l in lines[1:])


def test_compare_not_comparable(tmp_path, real_report, capsys):
    other = copy.deepcopy(real_report)
    other["evidence_payload"]["comparable_inputs"]["runtime_versions"]["pytest"] = "0.0.1"
    rehash(other)
    assert cli.main(["compare", write(tmp_path / "a.json", real_report), write(tmp_path / "b.json", other)]) == 1
    assert capsys.readouterr().out.splitlines()[0] == "not comparable"


def test_edited_payload_is_rejected_with_exit_2_and_no_verdict(tmp_path, real_report, capsys):
    other = copy.deepcopy(real_report)
    other["evidence_payload"]["production_code_digest"] = "f" * 64  # hash not recomputed
    rc = cli.main(["compare", write(tmp_path / "a.json", real_report), write(tmp_path / "b.json", other)])
    out = capsys.readouterr()
    assert rc == 2 and "evidence_hash" in out.err and out.out == ""


def test_missing_and_garbage_files_exit_2(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("not json")
    assert cli.main(["compare", str(bad), str(bad)]) == 2
    assert cli.main(["compare", str(tmp_path / "missing.json"), str(bad)]) == 2


def test_run_failure_exits_1_without_report(tmp_path, monkeypatch, capsys):
    from ghostproof.engine.markers import RunFailure

    def boom(*a, **k):
        raise RunFailure("undeclared_requirement_marker", "undeclared requirement marker", {"node_id": "n"})

    monkeypatch.setattr(cli, "run_fixture", boom)
    assert cli.main(["run", "payment_retry", "--out", str(tmp_path / "x.json")]) == 1
    assert "undeclared_requirement_marker" in capsys.readouterr().err and not (tmp_path / "x.json").exists()


def test_failed_run_still_writes_the_report_and_exits_1(tmp_path, monkeypatch, real_report):
    failed = copy.deepcopy(real_report)
    failed["run_metadata"].update(run_status="failed", failure="run deadline exceeded")
    monkeypatch.setattr(cli, "run_fixture", lambda *a, **k: failed)
    out = tmp_path / "f.json"
    assert cli.main(["run", "payment_retry", "--out", str(out)]) == 1
    assert out.exists() and rp.parse_report(out.read_bytes())["run_metadata"]["run_status"] == "failed"


def test_cli_and_backend_share_the_engine_entry_point():
    from ghostproof.engine import run
    assert cli.run_fixture is run.run_fixture
