"""Marker_Collector: Claims come from the tests' own ``req`` markers (Requirements 4.1 to 4.7)."""

from __future__ import annotations

from collections.abc import Mapping

from ghostproof.engine import runner
from ghostproof.engine.classify import _Invalid, _parse_records


class RunFailure(Exception):
    """A failure that fails the whole Run. ``error_code`` is stable, ``reason`` is the exact text."""

    def __init__(self, error_code: str, reason: str, detail: dict | None = None) -> None:
        super().__init__(f"{error_code}: {reason}")
        self.error_code = error_code
        self.reason = reason
        self.detail = detail or {}


def collect_claims(
    scenario: str,
    work_files: Mapping[str, bytes],
    test_files: tuple[str, ...],
    declared_requirements: set[str],
    *,
    deadline_at: float | None = None,
    cfg: runner.RunnerConfig | None = None,
) -> tuple[dict[str, tuple[str, ...]], dict]:
    """Collect ``{requirement_id: sorted node ids}`` for one Scenario.

    Returns (claims, diagnostics). Raises RunFailure for marker errors and collection failures."""
    ex = runner.execute(work_files, list(test_files), deadline_at=deadline_at, cfg=cfg, collect_only=True)
    run = ex.run
    if ex.termination_failed:
        raise RunFailure("termination_failed", "termination failed", {"scenario": scenario})
    if run.process == "timeout":
        raise RunFailure("collection_timeout", "collection timed out", {"scenario": scenario})
    if run.process == "run_budget":
        raise RunFailure("run_deadline_exceeded", "run deadline exceeded", {"scenario": scenario})
    if run.process != "exited":
        raise RunFailure("collection_infrastructure_error", "collection infrastructure error",
                         {"scenario": scenario, "process": run.process})
    try:
        parsed = _parse_records(run.records)
    except _Invalid as exc:
        raise RunFailure("collection_infrastructure_error", "collection infrastructure error",
                         {"scenario": scenario, "why": str(exc)}) from None
    if parsed.exitstatus != run.exit_status:
        raise RunFailure("collection_infrastructure_error", "collection infrastructure error", {"scenario": scenario})
    if run.exit_status == 2 and parsed.collect_errors:
        raise RunFailure("baseline_collection_error", "baseline collection error",
                         {"scenario": scenario, "node_ids": sorted(e["node_id"] for e in parsed.collect_errors)})
    if run.exit_status == 5 and parsed.inventory == []:
        return {}, ex.diagnostics
    if run.exit_status != 0 or parsed.inventory is None:
        raise RunFailure("collection_infrastructure_error", "collection infrastructure error",
                         {"scenario": scenario, "exit_status": run.exit_status})

    items = {i["node_id"]: i for i in next(r for r in run.records if r["kind"] == "inventory")["items"]}
    claims: dict[str, set[str]] = {}
    for node_id in sorted(items):
        for mark in items[node_id].get("req", []):
            args, kwargs = mark.get("args", []), mark.get("kwargs", [])
            if len(args) != 1 or not isinstance(args[0], str) or kwargs:
                raise RunFailure("malformed_requirement_marker", "malformed requirement marker",
                                 {"scenario": scenario, "node_id": node_id})
            if args[0] not in declared_requirements:
                raise RunFailure("undeclared_requirement_marker", "undeclared requirement marker",
                                 {"scenario": scenario, "node_id": node_id, "requirement_id": args[0]})
            claims.setdefault(args[0], set()).add(node_id)
    return {r: tuple(sorted(ids)) for r, ids in sorted(claims.items())}, ex.diagnostics
