"""GhostProof CLI: reproduce a Run locally through the same engine path as the Backend (Requirements 12.1 to 12.6).

    ghostproof run <fixture_id> --out <path> [--environment-label local|ci]
    ghostproof compare <report_a> <report_b>

No fixture directory, source path, test path or execution parameter is accepted.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ghostproof.engine import report as report_mod
from ghostproof.engine.markers import RunFailure
from ghostproof.engine.run import UnknownFixture, run_fixture
from ghostproof.engine.runner import UnsupportedPlatform


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ghostproof", description="GhostProof verification engine CLI")
    sub = p.add_subparsers(dest="command", required=True)
    r = sub.add_parser("run", help="run a bundled Fixture and write its Report")
    r.add_argument("fixture_id")
    r.add_argument("--out", required=True, help="output file for the Canonical_JSON Report")
    r.add_argument("--environment-label", choices=("local", "ci"), default="local",
                   help="recorded in Run_Metadata only; does not affect execution")
    c = sub.add_parser("compare", help="compare the Evidence_Payloads of two Reports")
    c.add_argument("report_a")
    c.add_argument("report_b")
    return p


def _cmd_run(args: argparse.Namespace) -> int:
    try:
        rep = run_fixture(args.fixture_id, environment_label=args.environment_label, evidence_source="live")
    except UnknownFixture as exc:
        print(f"unknown fixture id: {exc.fixture_id}", file=sys.stderr)
        print("valid fixture ids: " + ", ".join(exc.valid), file=sys.stderr)
        return 2
    except RunFailure as exc:
        print(f"run failed: {exc.error_code}: {exc.reason}", file=sys.stderr)
        if exc.detail:
            print(f"detail: {exc.detail}", file=sys.stderr)
        return 1
    except UnsupportedPlatform as exc:
        print(f"run failed: {exc.error_code}: {exc}", file=sys.stderr)
        return 1
    try:
        data = report_mod.serialize(rep)
    except report_mod.ReportError as exc:
        print(f"run failed: {exc.code}: {exc}", file=sys.stderr)
        return 1
    Path(args.out).write_bytes(data)
    meta = rep["run_metadata"]
    print(f"wrote {args.out} ({len(data)} bytes) evidence_hash={rep['evidence_hash']} run_status={meta['run_status']}")
    if meta["failure"]:
        print(f"failure: {meta['failure']}", file=sys.stderr)
    return 0 if meta["run_status"] == "completed" else 1


def _load(path: str) -> dict:
    return report_mod.parse_report(Path(path).read_bytes())


def _cmd_compare(args: argparse.Namespace) -> int:
    try:
        a, b = _load(args.report_a), _load(args.report_b)
    except (report_mod.ReportError, OSError) as exc:
        print(f"invalid input: {exc}", file=sys.stderr)
        return 2
    verdict, paths = report_mod.compare_reports(a, b)
    print(verdict)
    for p in paths:
        print(f"  {p}")
    return 0 if verdict == "identical" else 1


def main(argv: list[str] | None = None) -> int:
    try:
        args = _parser().parse_args(argv)
    except SystemExit as exc:  # argparse usage errors already exit with 2
        return int(exc.code) if isinstance(exc.code, int) else 2
    return _cmd_run(args) if args.command == "run" else _cmd_compare(args)


if __name__ == "__main__":
    raise SystemExit(main())
