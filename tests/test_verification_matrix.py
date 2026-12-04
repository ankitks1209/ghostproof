"""Task 18.5: the verification matrix is current, complete, and cites files that exist."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_verification_matrix as m  # noqa: E402

PATH_RE = re.compile(r"[A-Za-z0-9_./-]+\.(?:tsx|ts|py|md|yml|yaml|json|mjs)(?![A-Za-z])")


def test_committed_matrix_is_current():
    assert (ROOT / "docs" / "verification-matrix.md").read_text() == m.render()


def test_every_criterion_of_requirements_1_to_21_is_listed():
    reqs = m.criteria()
    assert [r[0] for r in reqs] == [str(i) for i in range(1, 22)]
    assert sum(len(c) for _, _, c in reqs) == 207
    text = (ROOT / "docs" / "verification-matrix.md").read_text()
    for _, _, crit in reqs:
        for cid, _ in crit:
            assert f"| {cid} |" in text, cid


def test_every_cited_file_exists():
    missing = [(cid, p) for cid, (_, evidence, _) in m.E.items() for p in PATH_RE.findall(evidence) if not (ROOT / p).exists()]
    assert not missing, missing


def test_gaps_are_listed_not_hidden():
    for cid in ("19.6", "19.9"):
        assert m.E[cid][0] == "G", cid          # Gate B items stay Pending until the human records them
    for cid in ("15.1", "19.4", "19.5", "19.7"):
        assert m.E[cid][0] == "M" and m.E[cid][2], cid   # measured on the hosted deployment, decision still pending
    for cid in ("5.7", "5.8", "8.9", "13.3", "15.8", "17.11", "18.4", "18.8", "18.9", "18.10", "19.8", "19.10", "20.3", "20.4"):
        assert m.E[cid][0] in ("P", "G") and m.E[cid][2], cid   # partial entries must say what is missing
    assert all(m.E[c][1] for c in m.E)


def test_hosted_historical_evidence_is_never_the_only_evidence_for_a_verified_status():
    for cid, (status, evidence, _) in m.E.items():
        if "gate-b-historical" in evidence:
            assert status in ("G", "P", "T"), cid
            assert status != "T" or "tests/" in evidence, cid


def test_matrix_mentions_that_gate_b_is_not_passed():
    text = (ROOT / "docs" / "verification-matrix.md").read_text()
    assert "Gate B is **not** passed" in text
