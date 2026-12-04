"""Outcome_Classifier: conservative, total, phase-aware classification (Requirements 4.5, 7, 9).

Pure functions. The pytest exit status is supporting data only: it is reconciled with the
structured records and never decides an Outcome alone. Any state that cannot be explained
becomes an inconclusive Outcome, never KILLED or SURVIVED.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

Outcome = Literal[
    "KILLED", "SURVIVED", "INVALID_MUTANT", "TIMEOUT", "INFRASTRUCTURE_ERROR",
    "COLLECTION_ERROR", "TEST_ERROR", "EMPTY_CLAIM", "NO_EXECUTED_TESTS",
    "INCOMPLETE_EXECUTION", "NOT_RUN",
]
BaselineOutcome = Literal["PASS", "EMPTY_CLAIM", "BASELINE_FAILED", "UNSTABLE_BASELINE", "NOT_RUN"]

OUTCOMES: tuple[str, ...] = (
    "KILLED", "SURVIVED", "INVALID_MUTANT", "TIMEOUT", "INFRASTRUCTURE_ERROR",
    "COLLECTION_ERROR", "TEST_ERROR", "EMPTY_CLAIM", "NO_EXECUTED_TESTS",
    "INCOMPLETE_EXECUTION", "NOT_RUN",
)
BASELINE_OUTCOMES: tuple[str, ...] = ("PASS", "EMPTY_CLAIM", "BASELINE_FAILED", "UNSTABLE_BASELINE", "NOT_RUN")

# Runner statuses (what the Test_Runner knows about the process).
PROCESS_STATUSES = (
    "exited", "timeout", "run_budget", "signal", "launch_failed", "copy_failed",
    "digest_mismatch", "output_limit",
)

SETUP_STATES = ("passed", "error", "skipped")
CALL_STATES = ("passed", "failed", "skipped", "xfailed", "xpassed")
TEARDOWN_STATES = ("passed", "error")
_PHASE_STATES = {"setup": SETUP_STATES, "call": CALL_STATES, "teardown": TEARDOWN_STATES}

INVALID_REPORT = "invalid execution report"


@dataclass(frozen=True)
class PhaseResult:
    node_id: str
    collection: str          # passed | error
    setup: str               # passed | error | skipped | none
    call: str                # passed | failed | skipped | xfailed | xpassed | none
    teardown: str            # passed | error | none
    error_code: str | None = None


@dataclass(frozen=True)
class RunOutput:
    """What the Test_Runner reports for one pytest subprocess."""
    process: str                              # one of PROCESS_STATUSES
    exit_status: int | None = None
    signal: int | None = None
    records: tuple[dict, ...] | None = None   # None: missing, unparseable, or over the limit


@dataclass(frozen=True)
class ExecutionResult:
    outcome: str
    error_code: str | None
    reason: str | None
    detail: dict[str, Any] = field(default_factory=dict)
    phase_results: tuple[PhaseResult, ...] = ()


@dataclass(frozen=True)
class BaselineResult:
    outcome: str
    error_code: str | None
    reason: str | None
    detail: dict[str, Any] = field(default_factory=dict)
    samples: tuple[tuple[PhaseResult, ...], ...] = ()


class _Invalid(Exception):
    pass


@dataclass
class _Parsed:
    collect_errors: list[dict]
    inventory: list[str] | None
    phases: dict[str, dict[str, str]]
    exitstatus: int


def _parse_records(records: tuple[dict, ...] | None) -> _Parsed:
    """Validate the structured records. Raises _Invalid for any contradiction."""
    if records is None or not isinstance(records, (tuple, list)) or not records:
        raise _Invalid("records missing")
    collect_errors: list[dict] = []
    inventory: list[str] | None = None
    phases: dict[str, dict[str, str]] = {}
    complete: dict | None = None
    for idx, rec in enumerate(records):
        if not isinstance(rec, dict) or not isinstance(rec.get("kind"), str):
            raise _Invalid("record without kind")
        if complete is not None:
            raise _Invalid("record after session completion")
        kind = rec["kind"]
        if kind == "collect_error":
            if not isinstance(rec.get("node_id"), str):
                raise _Invalid("collect_error without node_id")
            collect_errors.append(rec)
        elif kind == "inventory":
            if inventory is not None:
                raise _Invalid("duplicate inventory")
            items = rec.get("items")
            if not isinstance(items, list):
                raise _Invalid("inventory without items")
            ids = []
            for it in items:
                nid = it.get("node_id") if isinstance(it, dict) else None
                if not isinstance(nid, str):
                    raise _Invalid("inventory item without node_id")
                ids.append(nid)
            if len(set(ids)) != len(ids):
                raise _Invalid("duplicate inventory node id")
            inventory = ids
        elif kind == "phase":
            nid, phase, state = rec.get("node_id"), rec.get("phase"), rec.get("state")
            if not isinstance(nid, str) or phase not in _PHASE_STATES or state not in _PHASE_STATES[phase]:
                raise _Invalid("malformed phase record")
            per = phases.setdefault(nid, {})
            if phase in per:
                raise _Invalid("duplicate phase record")
            per[phase] = state
        elif kind == "complete":
            if not isinstance(rec.get("exitstatus"), int) or isinstance(rec.get("exitstatus"), bool):
                raise _Invalid("complete without exitstatus")
            if rec.get("records") != idx:
                raise _Invalid("record count mismatch")
            complete = rec
        else:
            raise _Invalid("unknown record kind")
    if complete is None:
        raise _Invalid("no session-completion record")
    return _Parsed(collect_errors, inventory, phases, complete["exitstatus"])


def _phase_results(claim: tuple[str, ...], p: _Parsed) -> tuple[PhaseResult, ...]:
    ids = sorted(set(claim) | set(p.inventory or ()) | set(p.phases))
    errs = {e["node_id"] for e in p.collect_errors}
    out = []
    for nid in ids:
        ph = p.phases.get(nid, {})
        out.append(PhaseResult(
            node_id=nid,
            collection="error" if nid in errs else "passed",
            setup=ph.get("setup", "none"),
            call=ph.get("call", "none"),
            teardown=ph.get("teardown", "none"),
        ))
    return tuple(out)


def _res(outcome: str, error_code: str | None, reason: str | None, detail: dict | None = None,
         phases: tuple[PhaseResult, ...] = ()) -> ExecutionResult:
    return ExecutionResult(outcome, error_code, reason, detail or {}, phases)


def _invalid_report(why: str) -> ExecutionResult:
    return _res("INFRASTRUCTURE_ERROR", "invalid_execution_report", INVALID_REPORT, {"why": why})


def classify_execution(
    claim: tuple[str, ...],
    run: RunOutput | None,
    *,
    invalid_mutant: bool = False,
) -> ExecutionResult:
    """Assign exactly one Outcome to one Execution (totality, 9.11)."""
    try:
        return _classify(tuple(claim), run, invalid_mutant)
    except Exception:  # noqa: BLE001 - totality: never raise, never KILLED/SURVIVED
        return _res("INFRASTRUCTURE_ERROR", "unrecognized_execution_state",
                    "unrecognized execution state")


def _classify(claim: tuple[str, ...], run: RunOutput | None, invalid_mutant: bool) -> ExecutionResult:
    # Level 1
    if invalid_mutant:
        return _res("INVALID_MUTANT", "mutant_compile_failed", "mutated source fails compilation")
    # Levels 2 and 3: process status and reconciliation
    if run is None:
        if not claim:
            return _res("EMPTY_CLAIM", "empty_claim", "empty claim")
        return _res("INFRASTRUCTURE_ERROR", "unrecognized_execution_state", "unrecognized execution state")
    if run.process == "timeout":
        return _res("TIMEOUT", "execution_timeout", "execution exceeded the Execution_Timeout")
    if run.process == "run_budget":
        return _res("NOT_RUN", "run_deadline_exceeded", "run deadline exceeded")
    if run.process == "signal":
        return _res("INFRASTRUCTURE_ERROR", "unexpected_signal", "process ended by an unexpected signal",
                    {"signal": run.signal})
    if run.process == "launch_failed":
        return _res("INFRASTRUCTURE_ERROR", "launch_failed", "process launch failed")
    if run.process == "copy_failed":
        return _res("INFRASTRUCTURE_ERROR", "copy_failed", "disposable copy could not be created")
    if run.process == "digest_mismatch":
        return _res("INFRASTRUCTURE_ERROR", "code_digest_mismatch", "code digest mismatch")
    if run.process == "output_limit":
        return _res("INFRASTRUCTURE_ERROR", "output_limit_exceeded", "output limit exceeded")
    if run.process != "exited" or run.exit_status is None:
        return _res("INFRASTRUCTURE_ERROR", "unrecognized_execution_state", "unrecognized execution state")

    try:
        p = _parse_records(run.records)
    except _Invalid as exc:
        return _invalid_report(str(exc))
    if p.exitstatus != run.exit_status:
        return _invalid_report("completion exit status differs from process exit status")

    code = run.exit_status
    failed_call = any(ph.get("call") == "failed" for ph in p.phases.values())
    phase_err = any(ph.get("setup") == "error" or ph.get("teardown") == "error" for ph in p.phases.values())
    if code == 0:
        if failed_call or phase_err or p.collect_errors:
            return _invalid_report("exit 0 with failures")
    elif code == 1:
        # exit 1 also results from a strict xpass, which the plugin records as an xpassed call
        strict_xpass = any(ph.get("call") == "xpassed" for ph in p.phases.values())
        if not (failed_call or phase_err or strict_xpass) or p.collect_errors:
            return _invalid_report("exit 1 without a failure record")
    elif code == 2:
        if not p.collect_errors:
            return _invalid_report("exit 2 without a collection error")
    elif code == 4:
        # pytest reports a failing collector for a named node id, and an unknown node id, as a usage error (4)
        if not p.collect_errors:
            if p.inventory is not None:
                return _invalid_report("exit 4 with an inventory record")
            return _res("COLLECTION_ERROR", "claim_node_not_collected",
                        "a Claim node ID could not be collected", {"claim_node_ids": list(claim)})
    elif code == 5:
        if p.inventory is None or p.inventory:
            return _invalid_report("exit 5 with a non-empty inventory")
    else:
        return _res("INFRASTRUCTURE_ERROR", "unexpected_exit_status",
                    "unexpected pytest exit status", {"exit_status": code})
    if p.inventory is None and not p.collect_errors:
        return _invalid_report("no inventory record")

    phases = _phase_results(claim, p)

    # Level 4
    if p.collect_errors:
        return _res("COLLECTION_ERROR", "collection_failed", "collection failed",
                    {"node_ids": sorted({e["node_id"] for e in p.collect_errors})}, phases)

    claim_set = set(claim)
    # Level 5
    err_pairs = sorted(
        [nid, ph_name] for nid in claim_set for ph_name in ("setup", "teardown")
        if p.phases.get(nid, {}).get(ph_name) == "error"
    )
    if err_pairs:
        return _res("TEST_ERROR", "setup_or_teardown_error", "setup or teardown error",
                    {"errors": err_pairs}, phases)
    # Level 6
    if not claim:
        return _res("EMPTY_CLAIM", "empty_claim", "empty claim", {}, phases)

    executed = set(p.inventory or ())
    reached_call = sorted(n for n in claim_set if p.phases.get(n, {}).get("call", "none") != "none")
    # Level 7
    if not reached_call:
        return _res("NO_EXECUTED_TESTS", "no_call_phase", "no Claim node ID reached the call phase",
                    {"claim_node_ids": sorted(claim_set)}, phases)
    # Level 8
    missing = sorted(claim_set - executed)
    extra = sorted(executed - claim_set)
    skipped = sorted(n for n in claim_set if "skipped" in (p.phases.get(n, {}).get("setup"), p.phases.get(n, {}).get("call")))
    xfailed = sorted(n for n in claim_set if p.phases.get(n, {}).get("call") == "xfailed")
    xpassed = sorted(n for n in claim_set if p.phases.get(n, {}).get("call") == "xpassed")
    no_call = sorted(n for n in claim_set if p.phases.get(n, {}).get("call", "none") == "none")
    if missing or extra or skipped or xfailed or xpassed or no_call:
        return _res("INCOMPLETE_EXECUTION", "incomplete_execution", "executed tests differ from the Claim",
                    {"missing": missing, "extra": extra, "skipped": skipped, "xfailed": xfailed,
                     "xpassed": xpassed, "no_call_result": no_call}, phases)
    # Every claim node: setup passed, call passed|failed, teardown passed (levels 5 and 8 cleared).
    all_ok = all(
        p.phases[n].get("setup") == "passed" and p.phases[n].get("teardown") == "passed"
        and p.phases[n].get("call") in ("passed", "failed")
        for n in claim_set
    )
    failed_nodes = sorted(n for n in claim_set if p.phases[n]["call"] == "failed")
    # Level 9
    if all_ok and failed_nodes and code == 1:
        return _res("KILLED", None, None, {"failed_node_ids": failed_nodes}, phases)
    # Level 10
    if all_ok and not failed_nodes and code == 0:
        return _res("SURVIVED", None, None, {"node_ids": sorted(claim_set)}, phases)
    # Level 11 fallback
    return _res("INFRASTRUCTURE_ERROR", "unrecognized_execution_state", "unrecognized execution state",
                {}, phases)


# --- Baseline ----------------------------------------------------------------
def classify_baseline(claim: tuple[str, ...], samples: list[RunOutput | None]) -> BaselineResult:
    """Baseline_Outcome for one (Scenario, requirement) from its stability samples (7.2, 7.3, 7.7)."""
    claim = tuple(claim)
    if not claim:
        return BaselineResult("EMPTY_CLAIM", "empty_claim", "empty claim")
    if not samples:
        return BaselineResult("NOT_RUN", "run_deadline_exceeded", "run deadline exceeded")
    results = [classify_execution(claim, s) for s in samples]
    phases = tuple(r.phase_results for r in results)
    if any(r.outcome == "NOT_RUN" for r in results):
        return BaselineResult("NOT_RUN", "run_deadline_exceeded", "run deadline exceeded", {}, phases)

    def sig(r: ExecutionResult) -> tuple:
        return (r.outcome, r.error_code,
                tuple((p.node_id, p.collection, p.setup, p.call, p.teardown) for p in r.phase_results))

    sigs = {sig(r) for r in results}
    if len(sigs) > 1:
        by_node: dict[str, set[tuple]] = {}
        for r in results:
            for q in r.phase_results:
                by_node.setdefault(q.node_id, set()).add((q.collection, q.setup, q.call, q.teardown))
        seen = {q.node_id for r in results for q in r.phase_results}
        differing = sorted(n for n in seen
                           if len(by_node[n]) > 1 or any(n not in {q.node_id for q in r.phase_results} for r in results))
        return BaselineResult("UNSTABLE_BASELINE", "unstable_baseline", "baseline samples differ",
                              {"differing_node_ids": differing, "sample_outcomes": [r.outcome for r in results]}, phases)
    first = results[0]
    if first.outcome == "SURVIVED":
        return BaselineResult("PASS", None, None, {}, phases)
    code = first.error_code if first.outcome != "KILLED" else "baseline_test_failed"
    return BaselineResult("BASELINE_FAILED", code, first.reason or "baseline tests failed",
                          {"sample_outcome": first.outcome, **first.detail}, phases)


@dataclass(frozen=True)
class Exclusion:
    outcome: str
    error_code: str | None
    reason: str


def exclusion_for(baseline_outcome: str) -> Exclusion | None:
    """Outcome given to every associated Mutant and the Controlled_Challenge when the
    pair's baseline excludes execution (4.5, 7.4). None means: execute normally."""
    if baseline_outcome == "PASS":
        return None
    if baseline_outcome == "EMPTY_CLAIM":
        return Exclusion("EMPTY_CLAIM", "empty_claim", "empty claim")
    if baseline_outcome == "BASELINE_FAILED":
        return Exclusion("NOT_RUN", "baseline_failed", baseline_outcome)
    if baseline_outcome == "UNSTABLE_BASELINE":
        return Exclusion("NOT_RUN", "unstable_baseline", baseline_outcome)
    if baseline_outcome == "NOT_RUN":
        return Exclusion("NOT_RUN", "run_deadline_exceeded", "run deadline exceeded")
    return Exclusion("NOT_RUN", "unrecognized_execution_state", "unrecognized baseline state")
