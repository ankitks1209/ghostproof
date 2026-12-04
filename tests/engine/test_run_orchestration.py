"""Task 9.5, 9.6: Run orchestration with a fake runner (Requirements 4.5, 7.4, 10.12, 15.5, 6.5)."""

from __future__ import annotations

import pytest

from ghostproof.engine import report as rp, run as run_mod, runner
from ghostproof.engine.classify import RunOutput
from ghostproof.engine.markers import RunFailure
from ghostproof.engine.registry import FixtureRegistry
from ghostproof.engine.runner import ExecutionRecord

FX = FixtureRegistry().load_all()[0]["payment_retry"]
ORIGINAL = FX.read("payment/retry.py")
REQS = ["PAY-001", "PAY-003"]


def nodes(sc, req):
    return [f"tests_{sc}/test_retry.py::t_{req}_{i}" for i in (1, 2)]


def records(items, phases, code):
    out = [{"kind": "inventory", "items": items}]
    out += [{"kind": "phase", "node_id": n, "phase": ph, "state": st} for (n, ph), st in phases.items()]
    out.append({"kind": "complete", "exitstatus": code, "records": len(out)})
    return tuple(out)


class Fake:
    """Scriptable stand-in for runner.execute."""

    def __init__(self, claims=None, behave=None):
        self.calls = []
        self.claims = claims if claims is not None else {sc: {r: nodes(sc, r) for r in REQS} for sc in ("weak", "improved")}
        self.behave = behave or (lambda sc, targets, mutated, n: "pass")
        self.baseline_calls = {}

    def __call__(self, work_files, targets, *, collect_only=False, **kw):
        sc = "weak" if any("tests_weak" in p for p in work_files) else "improved"
        if collect_only:
            items = [{"node_id": n, "req": [{"args": [r], "kwargs": []}]} for r, ids in self.claims[sc].items() for n in ids]
            if not items:
                return ExecutionRecord(RunOutput("exited", 5, None, records([], {}, 5)))
            return ExecutionRecord(RunOutput("exited", 0, None, records(items, {}, 0)))
        mutated = work_files["payment/retry.py"] != ORIGINAL
        key = (sc, tuple(targets), mutated)
        n = self.baseline_calls[key] = self.baseline_calls.get(key, 0) + 1
        self.calls.append(key)
        verdict = self.behave(sc, tuple(targets), mutated, n)
        if verdict == "timeout":
            return ExecutionRecord(RunOutput("timeout"))
        if verdict == "stuck":
            return ExecutionRecord(RunOutput("timeout"), termination_failed=True)
        phases = {}
        for i, t in enumerate(targets):
            phases.update({(t, "setup"): "passed", (t, "call"): "failed" if verdict == "fail" and i == 0 else "passed",
                           (t, "teardown"): "passed"})
        code = 1 if verdict == "fail" else 0
        return ExecutionRecord(RunOutput("exited", code, None, records([{"node_id": t, "req": []} for t in targets], phases, code)))


def go(monkeypatch, fake, **kw):
    monkeypatch.setattr(runner, "execute", fake)
    seen = []
    rep = run_mod.run_fixture("payment_retry", environment_label="local", evidence_source="live",
                              progress_callback=lambda a, b: seen.append((a, b)), **kw)
    return rep, seen


def req(rep, sc, r):
    return rep["evidence_payload"]["scenarios"][sc]["requirements"][r]


def test_happy_path_with_scripted_results(monkeypatch):
    # improved kills everything, weak kills nothing: every mutant is weak-survived/improved-killed
    fake = Fake(behave=lambda sc, t, mutated, n: ("fail" if sc == "improved" else "pass") if mutated else "pass")
    rep, seen = go(monkeypatch, fake)
    rp.validate_report(rep)
    assert rep["run_metadata"]["run_status"] == "completed"
    c = rep["evidence_payload"]["comparisons"]
    assert len(c["PAY-001"]["weak_survived_improved_killed"]) == 4 and len(c["PAY-003"]["weak_survived_improved_killed"]) == 2
    assert req(rep, "weak", "PAY-003")["challenge_results"]["CC-1"]["outcome"] == "SURVIVED"
    assert req(rep, "improved", "PAY-003")["challenge_results"]["CC-1"]["outcome"] == "KILLED"
    assert seen[-1][0] == seen[-1][1] and [a for a, _ in seen] == sorted(a for a, _ in seen)  # progress reaches planned


def test_two_baseline_samples_run_before_any_mutant(monkeypatch):
    fake = Fake()
    go(monkeypatch, fake)
    firsts = {}
    for i, (sc, t, mutated) in enumerate(fake.calls):
        firsts.setdefault((sc, t, mutated), i)
    for sc in ("weak", "improved"):
        for r in REQS:
            t = tuple(nodes(sc, r))
            assert fake.baseline_calls[(sc, t, False)] == 2
            assert firsts[(sc, t, False)] < min(i for i, (s, tt, m) in enumerate(fake.calls) if s == sc and tt == t and m)


def test_failed_baseline_keeps_full_inventory_as_not_run(monkeypatch):
    fake = Fake(behave=lambda sc, t, mutated, n: "fail" if (sc == "weak" and t == tuple(nodes("weak", "PAY-001")) and not mutated) else "pass")
    rep, _ = go(monkeypatch, fake)
    ev = req(rep, "weak", "PAY-001")
    assert ev["baseline"]["outcome"] == "BASELINE_FAILED"
    assert len(ev["mutant_results"]) == 4 and all(r["outcome"] == "NOT_RUN" and r["reason"] == "BASELINE_FAILED"
                                                 for r in ev["mutant_results"].values())
    assert ev["summary"]["counts"]["NOT_RUN"] == 4 == ev["summary"]["planned_mutants"] and ev["summary"]["adequacy"] == "N/A"
    assert ev["summary"]["incomplete_analysis"] is True
    assert not any(m for (sc, t, m) in fake.calls if sc == "weak" and t == tuple(nodes("weak", "PAY-001")))
    assert req(rep, "improved", "PAY-001")["baseline"]["outcome"] == "PASS"


def test_unstable_baseline_blocks_pair(monkeypatch):
    fake = Fake(behave=lambda sc, t, mutated, n: ("fail" if n == 2 else "pass") if (sc == "improved" and not mutated and t == tuple(nodes("improved", "PAY-003"))) else "pass")
    rep, _ = go(monkeypatch, fake)
    ev = req(rep, "improved", "PAY-003")
    assert ev["baseline"]["outcome"] == "UNSTABLE_BASELINE"
    assert all(r["outcome"] == "NOT_RUN" and r["reason"] == "UNSTABLE_BASELINE" for r in
               [*ev["mutant_results"].values(), *ev["challenge_results"].values()])


def test_empty_claim_yields_empty_claim_results_and_executes_nothing(monkeypatch):
    claims = {"weak": {"PAY-001": nodes("weak", "PAY-001")}, "improved": {r: nodes("improved", r) for r in REQS}}
    fake = Fake(claims=claims)
    rep, _ = go(monkeypatch, fake)
    ev = req(rep, "weak", "PAY-003")
    assert ev["claim"] == [] and ev["baseline"]["outcome"] == "EMPTY_CLAIM"
    assert all(r["outcome"] == "EMPTY_CLAIM" for r in [*ev["mutant_results"].values(), *ev["challenge_results"].values()])
    assert not any(sc == "weak" and any("PAY-003" in x for x in t) for sc, t, _ in fake.calls)


def test_no_tests_at_all_gives_all_empty_claims(monkeypatch):
    rep, _ = go(monkeypatch, Fake(claims={"weak": {}, "improved": {}}))
    assert all(req(rep, s, r)["baseline"]["outcome"] == "EMPTY_CLAIM" for s in ("weak", "improved") for r in REQS)


def test_timeout_is_recorded_not_hidden(monkeypatch):
    rep, _ = go(monkeypatch, Fake(behave=lambda sc, t, mutated, n: "timeout" if mutated and sc == "weak" else "pass"))
    counts = req(rep, "weak", "PAY-001")["summary"]["counts"]
    assert counts["TIMEOUT"] == 4 and req(rep, "weak", "PAY-001")["mutant_results"][next(iter(req(rep, "weak", "PAY-001")["mutant_results"]))]["reason"]


def test_deadline_exhaustion_mid_run_marks_rest_not_run_and_fails(monkeypatch):
    class Budget(run_mod._Budget):
        def __init__(self, s):
            super().__init__(s)
            self.n = 0

        def exhausted(self):
            self.n += 1
            return self.n > 12

    monkeypatch.setattr(run_mod, "_Budget", Budget)
    rep, seen = go(monkeypatch, Fake())
    meta = rep["run_metadata"]
    assert meta["run_status"] == "failed" and meta["failure"] == "run deadline exceeded"
    outs = [r for s in ("weak", "improved") for q in REQS for r in
            [*req(rep, s, q)["mutant_results"].values(), *req(rep, s, q)["challenge_results"].values()]]
    assert any(r["outcome"] == "NOT_RUN" and r["reason"] == "run deadline exceeded" and r["error_code"] == "run_deadline_exceeded" for r in outs)
    assert seen[-1][0] == seen[-1][1]
    rp.validate_report(rep)


def test_termination_failed_stops_the_run(monkeypatch):
    rep, _ = go(monkeypatch, Fake(behave=lambda sc, t, mutated, n: "stuck" if mutated else "pass"))
    meta = rep["run_metadata"]
    assert meta["run_status"] == "failed" and meta["failure"] == "termination_failed"
    outs = [r for s in ("weak", "improved") for q in REQS for r in req(rep, s, q)["mutant_results"].values()]
    assert any(r["reason"] == "run stopped" and r["error_code"] == "run_stopped" for r in outs)


def test_challenge_apply_failure_is_infrastructure_error(monkeypatch):
    monkeypatch.setattr(run_mod, "_challenge_apply", lambda f, ch: (None, None, "find text occurs 0 times, expected exactly once"))
    rep, _ = go(monkeypatch, Fake())
    res = req(rep, "weak", "PAY-003")["challenge_results"]["CC-1"]
    assert (res["outcome"], res["error_code"]) == ("INFRASTRUCTURE_ERROR", "challenge_apply_failed")
    assert rep["evidence_payload"]["controlled_challenges"][0]["source_sha256"] is None
    assert req(rep, "weak", "PAY-003")["summary"]["incomplete_analysis"] is True


def test_challenge_find_must_occur_exactly_once():
    ch = FX.manifest.controlled_challenges[0]
    data, diff, why = run_mod._challenge_apply(FX, ch)
    assert why is None and diff["original_lines"] == ["DEFAULT_MAX_ATTEMPTS = 3"] and diff["mutated_lines"] == ["DEFAULT_MAX_ATTEMPTS = 4"]
    from dataclasses import replace
    for find in ("not present anywhere", "e"):
        bad = replace(ch, modification=replace(ch.modification, find=find))
        assert run_mod._challenge_apply(FX, bad)[2] is not None


def test_marker_failure_fails_the_run_without_a_report(monkeypatch):
    fake = Fake()
    orig = fake.__call__

    def bad(work_files, targets, *, collect_only=False, **kw):
        rec = orig(work_files, targets, collect_only=collect_only, **kw)
        if collect_only:
            items = [{"node_id": "t::a", "req": [{"args": ["NOPE-1"], "kwargs": []}]}]
            return ExecutionRecord(RunOutput("exited", 0, None, records(items, {}, 0)))
        return rec

    monkeypatch.setattr(runner, "execute", bad)
    with pytest.raises(RunFailure) as e:
        run_mod.run_fixture("payment_retry", environment_label="local", evidence_source="live")
    assert e.value.error_code == "undeclared_requirement_marker"


def test_unknown_fixture_lists_valid_ids():
    with pytest.raises(run_mod.UnknownFixture) as e:
        run_mod.run_fixture("nope", environment_label="local", evidence_source="live")
    assert e.value.valid == ["payment_retry"]


def test_inventory_is_shared_and_identical_across_scenarios(monkeypatch):
    rep, _ = go(monkeypatch, Fake())
    for r in REQS:
        assert sorted(req(rep, "weak", r)["mutant_results"]) == sorted(req(rep, "improved", r)["mutant_results"])


def test_challenge_execution_uses_the_modified_file_digest(monkeypatch):
    seen = {}
    real = runner.execute

    def spy(work_files, targets, **kw):
        if not kw.get("collect_only") and work_files["payment/retry.py"] != ORIGINAL:
            seen.setdefault("expected", set()).add(kw["expected_production_digest"])
        return Fake()(work_files, targets, **kw)

    monkeypatch.setattr(runner, "execute", spy)
    run_mod.run_fixture("payment_retry", environment_label="local", evidence_source="live")
    assert len(seen["expected"]) >= 2 and FX.production_code_digest not in seen["expected"]
