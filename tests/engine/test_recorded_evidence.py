"""Task 11.2: the committed Recorded_Report and Fixture_Snapshot are exactly the approved bytes and validate."""

from __future__ import annotations

import hashlib
from pathlib import Path

from ghostproof.engine import canonical, report as rp
from ghostproof.engine.registry import FixtureRegistry
from ghostproof.engine.snapshot import verify_snapshot

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "evidence" / "recorded" / "payment_retry.json"
SNAPSHOT = ROOT / "evidence" / "recorded" / "payment_retry.snapshot.json"

APPROVED_REPORT_SHA256 = "5b5f35c71da9101d6ddb77413619c0b13f7ddc08d2039f153661f1b82e22ffdb"
APPROVED_SNAPSHOT_SHA256 = "377b2568688e493d097b4a677946ec5f60909cc9763332a0ef3a4d7397610218"
APPROVED_EVIDENCE_HASH = "31c51b18b3f4172d98e1a1aed332df079a9b56c4276609a756e42c5077cd1ecb"
RECORDED_REVISION = "4e59e35783de4935abc4e9906d50b0edc981ff0f"


def test_committed_files_are_the_approved_bytes():
    assert hashlib.sha256(REPORT.read_bytes()).hexdigest() == APPROVED_REPORT_SHA256
    assert hashlib.sha256(SNAPSHOT.read_bytes()).hexdigest() == APPROVED_SNAPSHOT_SHA256


def test_recorded_report_validates_and_is_canonical():
    data = REPORT.read_bytes()
    rep = rp.parse_report(data)
    assert rep["evidence_hash"] == APPROVED_EVIDENCE_HASH
    assert canonical.encode(rep) == data
    meta = rep["run_metadata"]
    assert meta["evidence_source"] == "recorded" and meta["run_status"] == "completed"
    assert meta["provenance"]["evaluated_source_revision"] == RECORDED_REVISION


def test_snapshot_verifies_against_the_report_and_the_bundled_fixture():
    rep = rp.parse_report(REPORT.read_bytes())
    assert verify_snapshot(SNAPSHOT.read_bytes(), rep) == []
    f = FixtureRegistry().load_all()[0]["payment_retry"]
    ci = rep["evidence_payload"]["comparable_inputs"]
    assert (ci["manifest_digest"], ci["file_digests"]) == (f.manifest_digest, f.file_digests)
    assert rep["evidence_payload"]["production_code_digest"] == f.production_code_digest


def test_measured_results_match_the_approved_summary():
    rep = rp.parse_report(REPORT.read_bytes())
    sc = rep["evidence_payload"]["scenarios"]
    got = {(s, r): (ev["summary"]["counts"]["KILLED"], ev["summary"]["counts"]["SURVIVED"], ev["baseline"]["outcome"])
           for s in sc for r, ev in sc[s]["requirements"].items()}
    assert got == {("weak", "PAY-001"): (2, 2, "PASS"), ("weak", "PAY-003"): (1, 1, "PASS"),
                   ("improved", "PAY-001"): (4, 0, "PASS"), ("improved", "PAY-003"): (2, 0, "PASS")}
    assert sc["weak"]["requirements"]["PAY-003"]["challenge_results"]["CC-1"]["outcome"] == "SURVIVED"
    assert sc["improved"]["requirements"]["PAY-003"]["challenge_results"]["CC-1"]["outcome"] == "KILLED"
    assert rep["evidence_payload"]["mutation"]["discards"]["counts"] == {"no_op": 0, "structure_mismatch": 0, "unlocatable_operator": 0}
