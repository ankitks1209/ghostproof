"""Record the reference Report and its Fixture_Snapshot (task 11.1, Requirements 11.7, 11.10, 18.1, 18.12).

Runs the CLI (the same engine path as the Backend), then sets Run_Metadata.evidence_source to ``recorded``.
Only Run_Metadata changes, so the Evidence_Hash is unchanged and the measured payload is never altered.

Usage: .venv/bin/python scripts/record_reference_report.py [--out-dir evidence/recorded] [--frontend-copy]

The working tree must be clean for engine, fixture and contract files, so the recorded revision is exactly the
code that ran. ``--frontend-copy`` also copies both files under frontend/src/recorded/. Do that only after the
human approves the measured Report (task 11.2) and authorizes Frontend work.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ghostproof.engine import report as report_mod  # noqa: E402
from ghostproof.engine.registry import FixtureRegistry  # noqa: E402
from ghostproof.engine.snapshot import build_snapshot, serialize_snapshot, verify_snapshot  # noqa: E402

FIXTURE_ID = "payment_retry"
GUARDED = ["ghostproof", "contracts", "pyproject.toml", "scripts", "docs/canonical-json.md", "docs/report-contract.md"]


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default="evidence/recorded")
    ap.add_argument("--frontend-copy", action="store_true")
    args = ap.parse_args()

    dirty = git("status", "--porcelain", "--", *GUARDED)
    if dirty:
        print("refusing to record: uncommitted changes in guarded paths:\n" + dirty, file=sys.stderr)
        return 2
    revision = git("rev-parse", "HEAD")

    out_dir = ROOT / args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "report.json"
        env = {**os.environ, "GHOSTPROOF_SOURCE_REVISION": revision}
        r = subprocess.run([sys.executable, "-m", "ghostproof.cli", "run", FIXTURE_ID, "--out", str(raw),
                            "--environment-label", "local"], cwd=ROOT, env=env, capture_output=True, text=True)
        sys.stdout.write(r.stdout)
        sys.stderr.write(r.stderr)
        if r.returncode != 0 or not raw.exists():
            print("the Run did not complete; nothing recorded", file=sys.stderr)
            return 1
        rep = report_mod.parse_report(raw.read_bytes())

    rep["run_metadata"]["evidence_source"] = "recorded"
    data = report_mod.serialize(rep)
    assert report_mod.parse_report(data)["evidence_hash"] == rep["evidence_hash"]

    fixture = FixtureRegistry().load_all()[0][FIXTURE_ID]
    snap = serialize_snapshot(build_snapshot(fixture, revision))
    problems = verify_snapshot(snap, rep)
    if problems:
        print("snapshot does not verify against the Report: " + "; ".join(problems), file=sys.stderr)
        return 1

    report_path, snap_path = out_dir / f"{FIXTURE_ID}.json", out_dir / f"{FIXTURE_ID}.snapshot.json"
    report_path.write_bytes(data)
    snap_path.write_bytes(snap)
    print(f"recorded {report_path.relative_to(ROOT)} ({len(data)} bytes) evidence_hash={rep['evidence_hash']}")
    print(f"recorded {snap_path.relative_to(ROOT)} ({len(snap)} bytes) revision={revision}")
    if args.frontend_copy:
        dest = ROOT / "frontend" / "src" / "recorded"
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(report_path, dest / report_path.name)
        shutil.copyfile(snap_path, dest / snap_path.name)
        print(f"copied both files to {dest.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
