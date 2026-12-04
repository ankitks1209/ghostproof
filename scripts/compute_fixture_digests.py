"""Print File_Digests for a bundled Fixture for human review. It never edits the manifest.

Usage: .venv/bin/python scripts/compute_fixture_digests.py payment_retry
Paste the printed ``file_digests`` object into ghostproof-fixture.json after reviewing the files.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "ghostproof" / "fixtures"


def main(argv: list[str]) -> int:
    if len(argv) != 2 or not argv[1].replace("_", "").replace("-", "").isalnum():
        print("usage: compute_fixture_digests.py <fixture_id>", file=sys.stderr)
        return 2
    base = ROOT / argv[1]
    if not base.is_dir():
        print(f"no such fixture directory: {argv[1]}", file=sys.stderr)
        return 2
    digests = {}
    for p in sorted(base.rglob("*")):
        rel = p.relative_to(base).as_posix()
        if p.is_file() and rel != "ghostproof-fixture.json" and "__pycache__" not in p.parts:
            digests[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    print(json.dumps({"file_digests": digests}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
