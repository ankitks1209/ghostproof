"""Cross-language Canonical_JSON vectors: the committed file matches the Python engine (the frontend test checks TypeScript)."""

from __future__ import annotations

import json
from pathlib import Path

from scripts.export_canonical_vectors import vectors_text  # type: ignore[import-not-found]

ROOT = Path(__file__).resolve().parents[2]


def test_committed_vectors_are_current():
    assert (ROOT / "contracts" / "canonical-vectors.json").read_text(encoding="utf-8") == vectors_text()


def test_vectors_cover_accept_and_reject_cases():
    v = json.loads(vectors_text())["vectors"]
    assert sum(1 for x in v if x.get("error")) >= 20 and sum(1 for x in v if "canonical" in x) >= 15
