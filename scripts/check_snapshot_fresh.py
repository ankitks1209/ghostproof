"""Fail when the committed Fixture_Snapshot no longer matches the bundled Fixture (task 18.1, K1).

The snapshot's own recorded revision is kept, so the check is about content: regenerating it from the Fixture on disk
must give the committed bytes. Also checks that the Frontend's bundled copies are byte-identical to the evidence files.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ghostproof.engine import canonical  # noqa: E402
from ghostproof.engine.registry import FixtureRegistry  # noqa: E402
from ghostproof.engine.snapshot import build_snapshot, serialize_snapshot  # noqa: E402

FIXTURE_ID = "payment_retry"


def main() -> int:
    problems: list[str] = []
    committed = (ROOT / "evidence" / "recorded" / f"{FIXTURE_ID}.snapshot.json").read_bytes()
    revision = canonical.decode(committed)["evaluated_source_revision"]
    fixtures, exclusions = FixtureRegistry().load_all()
    if FIXTURE_ID not in fixtures:
        problems.append(f"fixture {FIXTURE_ID} did not load: {exclusions}")
    else:
        fresh = serialize_snapshot(build_snapshot(fixtures[FIXTURE_ID], revision))
        if fresh != committed:
            problems.append("the committed snapshot differs from the bundled Fixture: re-record it through human review (task 11.2)")
    for name in (f"{FIXTURE_ID}.json", f"{FIXTURE_ID}.snapshot.json"):
        a, b = ROOT / "evidence" / "recorded" / name, ROOT / "frontend" / "src" / "recorded" / name
        if a.read_bytes() != b.read_bytes():
            problems.append(f"frontend/src/recorded/{name} differs from evidence/recorded/{name}")
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    print("snapshot and bundled copies are current")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
