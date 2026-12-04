"""Task 11.1, Property 26: two CLI Runs of the bundled Fixture compare identical (Requirement 11.7)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from ghostproof.engine import report as rp

ROOT = Path(__file__).resolve().parent.parent


def cli(*args, **kw):
    return subprocess.run([sys.executable, "-m", "ghostproof.cli", *args], cwd=ROOT, capture_output=True, text=True, **kw)


def test_two_cli_runs_compare_identical(tmp_path):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    assert cli("run", "payment_retry", "--out", str(a)).returncode == 0
    assert cli("run", "payment_retry", "--out", str(b), "--environment-label", "ci").returncode == 0
    ra, rb = rp.parse_report(a.read_bytes()), rp.parse_report(b.read_bytes())
    # preconditions of Requirement 11.7: no TIMEOUT, INFRASTRUCTURE_ERROR or NOT_RUN, no unstable or not-run baseline
    bad = {"TIMEOUT", "INFRASTRUCTURE_ERROR", "NOT_RUN"}
    for rep in (ra, rb):
        for sc in rep["evidence_payload"]["scenarios"].values():
            for ev in sc["requirements"].values():
                assert ev["baseline"]["outcome"] not in ("UNSTABLE_BASELINE", "NOT_RUN")
                assert not bad & {r["outcome"] for r in [*ev["mutant_results"].values(), *ev["challenge_results"].values()]}
    r = cli("compare", str(a), str(b))
    assert r.returncode == 0 and r.stdout.strip() == "identical", r.stdout + r.stderr
    assert ra["evidence_hash"] == rb["evidence_hash"]
    assert a.read_bytes() != b.read_bytes()  # run_metadata differs (run id, label, timestamps)
