"""Tasks 4.1 to 4.3: Outcome_Classifier (Requirements 4.5, 7.2 to 7.7, 9.2 to 9.16)."""

from __future__ import annotations

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from ghostproof.engine.classify import (
    BASELINE_OUTCOMES, OUTCOMES, RunOutput, classify_baseline, classify_execution, exclusion_for,
)

A, B = "t.py::test_a", "t.py::test_b"
CLAIM = (A, B)


def recs(items, phases, exitstatus, *, collect_errors=(), inventory=True, complete=True):
    """Build a record list. phases: {(node, phase): state}."""
    out = [{"kind": "collect_error", "node_id": n, "error_code": "collection_failed"} for n in collect_errors]
    if inventory:
        out.append({"kind": "inventory", "items": [{"node_id": n, "req": ["R-1"]} for n in items]})
    out += [{"kind": "phase", "node_id": n, "phase": ph, "state": st} for (n, ph), st in phases.items()]
    if complete:
        out.append({"kind": "complete", "exitstatus": exitstatus, "records": len(out)})
    return tuple(out)


def ok(node, call="passed"):
    return {(node, "setup"): "passed", (node, "call"): call, (node, "teardown"): "passed"}


def run(records, code, process="exited"):
    return RunOutput(process, code, None, records)


PASS_PH = {**ok(A), **ok(B)}


def outcome(r, claim=CLAIM, **kw):
    return classify_execution(claim, r, **kw)


# --- levels ------------------------------------------------------------------------
def test_survived_and_killed():
    assert outcome(run(recs(CLAIM, PASS_PH, 0), 0)).outcome == "SURVIVED"
    r = outcome(run(recs(CLAIM, {**ok(A), **ok(B, "failed")}, 1), 1))
    assert r.outcome == "KILLED" and r.detail["failed_node_ids"] == [B]
    assert r.error_code is None and r.reason is None


def test_levels_1_to_8_examples():
    assert outcome(None, invalid_mutant=True).outcome == "INVALID_MUTANT"
    assert outcome(RunOutput("timeout")).outcome == "TIMEOUT"
    assert outcome(RunOutput("run_budget")).outcome == "NOT_RUN"
    assert outcome(RunOutput("signal", None, 9)).error_code == "unexpected_signal"
    assert outcome(RunOutput("digest_mismatch")).reason == "code digest mismatch"
    assert outcome(RunOutput("launch_failed")).outcome == "INFRASTRUCTURE_ERROR"
    assert outcome(run(recs((), {}, 2, collect_errors=["t.py"], inventory=False), 2)).outcome == "COLLECTION_ERROR"
    assert outcome(run(recs(CLAIM, {**ok(A), (B, "setup"): "error"}, 1), 1)).outcome == "TEST_ERROR"
    assert outcome(None, claim=()).outcome == "EMPTY_CLAIM"
    assert outcome(run(recs((), {}, 5), 5)).outcome == "NO_EXECUTED_TESTS"
    inc = outcome(run(recs(CLAIM, {**ok(A, "failed"), (B, "setup"): "passed", (B, "call"): "skipped", (B, "teardown"): "passed"}, 1), 1))
    assert inc.outcome == "INCOMPLETE_EXECUTION" and inc.detail["skipped"] == [B]


def test_call_failure_plus_teardown_error_is_test_error():
    ph = {**ok(A, "failed"), (A, "teardown"): "error", **ok(B)}
    assert outcome(run(recs(CLAIM, ph, 1), 1)).outcome == "TEST_ERROR"


def test_call_failure_plus_skip_is_incomplete():
    ph = {**ok(A, "failed"), (B, "setup"): "passed", (B, "call"): "skipped", (B, "teardown"): "passed"}
    assert outcome(run(recs(CLAIM, ph, 1), 1)).outcome == "INCOMPLETE_EXECUTION"


def test_all_skipped_in_setup_reaches_no_call():
    ph = {(n, "setup"): "skipped" for n in CLAIM}
    assert outcome(run(recs(CLAIM, ph, 0), 0)).outcome == "NO_EXECUTED_TESTS"


@pytest.mark.parametrize("state,key", [("xfailed", "xfailed"), ("xpassed", "xpassed")])
def test_xfail_xpass_are_incomplete(state, key):
    r = outcome(run(recs(CLAIM, {**ok(A), **ok(B, state)}, 0), 0))
    assert r.outcome == "INCOMPLETE_EXECUTION" and r.detail[key] == [B]


def test_missing_and_extra_nodes_are_incomplete():
    r = outcome(run(recs((A,), ok(A), 0), 0))
    assert r.outcome == "INCOMPLETE_EXECUTION" and r.detail["missing"] == [B]
    r = outcome(run(recs((A, B, "t.py::test_c"), {**PASS_PH, **ok("t.py::test_c")}, 0), 0))
    assert r.outcome == "INCOMPLETE_EXECUTION" and r.detail["extra"] == ["t.py::test_c"]


def test_node_without_call_while_others_have_one():
    r = outcome(run(recs(CLAIM, {**ok(A), (B, "setup"): "passed"}, 0), 0))
    assert r.outcome == "INCOMPLETE_EXECUTION" and r.detail["no_call_result"] == [B]


def test_exit_status_never_decides_alone():
    # nonzero exit, no call failure recorded -> never KILLED
    assert outcome(run(recs(CLAIM, PASS_PH, 1), 1)).outcome == "INFRASTRUCTURE_ERROR"
    # exit 0 but a call failure recorded -> inconsistent
    assert outcome(run(recs(CLAIM, {**ok(A), **ok(B, "failed")}, 0), 0)).outcome == "INFRASTRUCTURE_ERROR"
    assert outcome(run(recs(CLAIM, {**ok(A), **ok(B, "failed")}, 0), 0)).reason == "invalid execution report"


@pytest.mark.parametrize("records,code", [
    (None, 0),
    ((), 0),
    (recs(CLAIM, PASS_PH, 0, complete=False), 0),
    (recs(CLAIM, PASS_PH, 1), 0),                                   # complete.exitstatus != process exit
    (recs(CLAIM, {**PASS_PH}, 0) + ({"kind": "phase", "node_id": A, "phase": "call", "state": "passed"},), 0),
    (({"kind": "inventory", "items": []}, {"kind": "inventory", "items": []}, {"kind": "complete", "exitstatus": 5, "records": 2}), 5),
    (({"kind": "phase", "node_id": A, "phase": "call", "state": "passed"},
      {"kind": "phase", "node_id": A, "phase": "call", "state": "failed"},
      {"kind": "complete", "exitstatus": 1, "records": 2}), 1),    # contradictory duplicates
    (({"kind": "phase", "node_id": A, "phase": "call", "state": "bogus"}, {"kind": "complete", "exitstatus": 0, "records": 1}), 0),
    (({"kind": "mystery"}, {"kind": "complete", "exitstatus": 0, "records": 1}), 0),
    (recs(CLAIM, PASS_PH, 0)[:-1] + ({"kind": "complete", "exitstatus": 0, "records": 99},), 0),
    (recs(CLAIM, PASS_PH, 0, inventory=False), 0),                  # no inventory
    (recs((A,), {}, 5), 5),                                         # exit 5 with items
    (recs((), {}, 4), 4),                                           # exit 4 with an inventory
    (recs((), {}, 2), 2),                                           # exit 2 without collect error
])
def test_reconciliation_failures_are_invalid_execution_report(records, code):
    r = outcome(run(records, code))
    assert r.outcome == "INFRASTRUCTURE_ERROR" and r.error_code == "invalid_execution_report"
    assert r.reason == "invalid execution report"


def test_exit_4_without_inventory_is_collection_error():
    r = outcome(run(recs((), {}, 4, inventory=False), 4))
    assert r.outcome == "COLLECTION_ERROR" and r.error_code == "claim_node_not_collected"


@pytest.mark.parametrize("code", [3, 6, 99, -1])
def test_unexpected_exit_status(code):
    r = outcome(run(recs(CLAIM, PASS_PH, code), code))
    assert r.outcome == "INFRASTRUCTURE_ERROR" and r.error_code == "unexpected_exit_status"


def test_precedence_overrides_call_failure():
    # timeout beats everything; collect error beats test error; invalid mutant beats timeout
    assert outcome(RunOutput("timeout"), invalid_mutant=True).outcome == "INVALID_MUTANT"
    ph = {**ok(A, "failed"), (B, "setup"): "error"}
    assert outcome(run(recs(CLAIM, ph, 1), 1)).outcome == "TEST_ERROR"
    r = outcome(run(recs(CLAIM, ph, 2, collect_errors=["t.py"]), 2))
    assert r.outcome == "COLLECTION_ERROR"


# --- Properties 19 to 21 -----------------------------------------------------------
_nodes = st.sampled_from([A, B, "t.py::test_c"])
_setup = st.sampled_from(["passed", "error", "skipped", None])
_call = st.sampled_from(["passed", "failed", "skipped", "xfailed", "xpassed", None])
_td = st.sampled_from(["passed", "error", None])


@st.composite
def _random_executions(draw):
    claim = tuple(sorted(draw(st.sets(_nodes, max_size=3))))
    inv = draw(st.one_of(st.none(), st.lists(_nodes, unique=True, max_size=3)))
    phases = {}
    for n in draw(st.sets(_nodes, max_size=3)):
        for ph, strat in (("setup", _setup), ("call", _call), ("teardown", _td)):
            v = draw(strat)
            if v is not None:
                phases[(n, ph)] = v
    collect = draw(st.lists(st.sampled_from(["t.py", "u.py"]), max_size=2))
    code = draw(st.sampled_from([0, 1, 2, 3, 4, 5, 9]))
    rec_code = draw(st.sampled_from([code, code, code, 0]))
    records = recs(inv or (), phases, rec_code, collect_errors=collect, inventory=inv is not None,
                   complete=draw(st.integers(0, 5)) > 0)
    return claim, code, records


@st.composite
def _near_clean_executions(draw):
    """Well-formed executions with a small chance of one perturbation, so KILLED and
    SURVIVED are reachable and each override condition is exercised."""
    claim = tuple(sorted(draw(st.sets(st.sampled_from([A, B]), min_size=1, max_size=2))))
    phases = {}
    for n in claim:
        phases.update(ok(n, draw(st.sampled_from(["passed", "passed", "failed"]))))
    items = list(claim)
    fail = any(v == "failed" for (n, ph), v in phases.items() if ph == "call")
    code = 1 if fail else 0
    perturb = draw(st.sampled_from(["none"] * 4 + ["td_error", "setup_error", "skip", "xfail", "xpass",
                                                    "extra_node", "drop_node", "bad_exit", "no_call"]))
    n0 = claim[0]
    if perturb == "td_error":
        phases[(n0, "teardown")] = "error"; code = 1
    elif perturb == "setup_error":
        phases[(n0, "setup")] = "error"; code = 1
    elif perturb == "skip":
        phases[(n0, "call")] = "skipped"
    elif perturb == "xfail":
        phases[(n0, "call")] = "xfailed"
    elif perturb == "xpass":
        phases[(n0, "call")] = "xpassed"
    elif perturb == "extra_node":
        items.append("t.py::test_extra"); phases.update(ok("t.py::test_extra"))
    elif perturb == "drop_node":
        items = items[1:]
    elif perturb == "bad_exit":
        code = 3 if code == 0 else 0
    elif perturb == "no_call":
        phases.pop((n0, "call"))
    return claim, code, recs(items, phases, code)


@st.composite
def executions(draw):
    claim, code, records = draw(st.one_of(_random_executions(), _near_clean_executions()))
    if draw(st.integers(0, 14)) == 0:
        records = None
    if draw(st.integers(0, 14)) == 0 and records:
        records = records + (records[len(records) // 2],)  # duplicate a record
    process = draw(st.sampled_from(["exited"] * 12 + ["timeout", "run_budget", "signal", "launch_failed",
                                                       "copy_failed", "digest_mismatch", "output_limit", "weird"]))
    return claim, RunOutput(process, code, 9, records), draw(st.integers(0, 12)) == 0


FAST = settings(max_examples=400, suppress_health_check=[HealthCheck.too_slow], deadline=None)


@FAST
@given(executions())
def test_property21_totality_and_reason(args):
    claim, r, bad = args
    res = classify_execution(claim, r, invalid_mutant=bad)
    assert res.outcome in OUTCOMES
    if res.outcome not in ("KILLED", "SURVIVED"):
        assert res.reason  # every inconclusive Outcome carries a reason


@FAST
@given(executions())
def test_property19_20_killed_survived_gating_and_override(args):
    claim, r, bad = args
    res = classify_execution(claim, r, invalid_mutant=bad)
    if res.outcome not in ("KILLED", "SURVIVED"):
        return
    # Reaching KILLED/SURVIVED requires a clean, consistent, complete process.
    assert not bad and r.process == "exited" and r.records is not None
    ph = {}
    for rec in r.records:
        if rec["kind"] == "phase":
            ph.setdefault(rec["node_id"], {})[rec["phase"]] = rec["state"]
        assert rec["kind"] != "collect_error"
    inv = next(rec for rec in r.records if rec["kind"] == "inventory")
    assert sorted(i["node_id"] for i in inv["items"]) == sorted(claim) and claim
    for n in claim:
        assert ph[n]["setup"] == "passed" and ph[n]["teardown"] == "passed"
        assert ph[n]["call"] in ("passed", "failed")
    failed = [n for n in claim if ph[n]["call"] == "failed"]
    if res.outcome == "KILLED":
        assert failed and r.exit_status == 1
    else:
        assert not failed and r.exit_status == 0


def test_override_property_each_higher_condition_blocks_killed():
    failing = {**ok(A, "failed"), **ok(B)}
    base = recs(CLAIM, failing, 1)
    assert outcome(run(base, 1)).outcome == "KILLED"
    for extra, expect in [
        ({(B, "teardown"): "error"}, "TEST_ERROR"),
        ({(B, "setup"): "error"}, "TEST_ERROR"),
        ({(B, "call"): "skipped"}, "INCOMPLETE_EXECUTION"),
        ({(B, "call"): "xfailed"}, "INCOMPLETE_EXECUTION"),
        ({(B, "call"): "xpassed"}, "INCOMPLETE_EXECUTION"),
    ]:
        assert outcome(run(recs(CLAIM, {**failing, **extra}, 1), 1)).outcome == expect
    assert outcome(run(base, 1), invalid_mutant=True).outcome == "INVALID_MUTANT"
    assert outcome(RunOutput("timeout", None, None, base)).outcome == "TIMEOUT"
    assert outcome(run(recs((A,), failing, 1), 1)).outcome == "INCOMPLETE_EXECUTION"


# --- Baseline (7.2, 7.3, 7.7) and exclusions (4.5, 7.4, 10.12) ------------------------
GOODRUN = run(recs(CLAIM, PASS_PH, 0), 0)
FAILRUN = run(recs(CLAIM, {**ok(A, "failed"), **ok(B)}, 1), 1)


def test_baseline_classification_table():
    assert classify_baseline((), [GOODRUN]).outcome == "EMPTY_CLAIM"
    assert classify_baseline(CLAIM, [GOODRUN, GOODRUN]).outcome == "PASS"
    assert classify_baseline(CLAIM, [FAILRUN, FAILRUN]).outcome == "BASELINE_FAILED"
    assert classify_baseline(CLAIM, [RunOutput("timeout")] * 2).outcome == "BASELINE_FAILED"
    skip = run(recs(CLAIM, {**ok(A), (B, "setup"): "passed", (B, "call"): "skipped", (B, "teardown"): "passed"}, 0), 0)
    assert classify_baseline(CLAIM, [skip, skip]).outcome == "BASELINE_FAILED"
    assert classify_baseline(CLAIM, [GOODRUN, FAILRUN]).outcome == "UNSTABLE_BASELINE"
    u = classify_baseline(CLAIM, [GOODRUN, FAILRUN])
    assert u.detail["differing_node_ids"] == [A]
    assert classify_baseline(CLAIM, [GOODRUN, RunOutput("run_budget")]).outcome == "NOT_RUN"
    assert classify_baseline(CLAIM, []).outcome == "NOT_RUN"
    assert classify_baseline(CLAIM, [None]).outcome == "BASELINE_FAILED"
    assert len(classify_baseline(CLAIM, [GOODRUN, GOODRUN]).samples) == 2


def test_baseline_pass_requires_exact_claim_ids():
    short = run(recs((A,), ok(A), 0), 0)
    assert classify_baseline(CLAIM, [short, short]).outcome == "BASELINE_FAILED"


@given(st.lists(st.sampled_from([GOODRUN, FAILRUN, RunOutput("timeout"), RunOutput("run_budget"), None]), max_size=3),
       st.booleans())
def test_baseline_outcome_always_in_value_set(samples, empty):
    b = classify_baseline(() if empty else CLAIM, samples)
    assert b.outcome in BASELINE_OUTCOMES


def test_exclusion_propagation():
    assert exclusion_for("PASS") is None
    e = exclusion_for("EMPTY_CLAIM")
    assert (e.outcome, e.reason) == ("EMPTY_CLAIM", "empty claim")
    for b in ("BASELINE_FAILED", "UNSTABLE_BASELINE"):
        e = exclusion_for(b)
        assert (e.outcome, e.reason) == ("NOT_RUN", b)
    e = exclusion_for("NOT_RUN")
    assert (e.outcome, e.reason) == ("NOT_RUN", "run deadline exceeded")
    assert exclusion_for("???").outcome == "NOT_RUN"


def test_property_generator_reaches_killed_and_survived():
    """Guards against a vacuous Property 19: the generator must hit both conclusive outcomes."""
    seen = set()

    @settings(max_examples=1500, deadline=None, suppress_health_check=[HealthCheck.too_slow])
    @given(executions())
    def probe(args):
        claim, r, bad = args
        seen.add(classify_execution(claim, r, invalid_mutant=bad).outcome)

    probe()
    assert {"KILLED", "SURVIVED"} <= seen, seen
    assert len(seen) >= 7, seen
