"""Tasks 12.1, 12.4: Run_Controller admission, slot release, retention (Requirements 15.1 to 15.12; Properties 28, 29)."""

from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest

from ghostproof.backend.controller import Busy, RunController
from ghostproof.engine import report as rp
from ghostproof.engine.markers import RunFailure

RECORDED = rp.parse_report((Path(__file__).resolve().parents[2] / "evidence" / "recorded" / "payment_retry.json").read_bytes())


class Gate:
    """A run_fn that blocks until released, so tests control when a Run ends."""

    def __init__(self, result=None, error=None):
        self.release = threading.Event()
        self.started = threading.Event()
        self.calls = 0
        self.result, self.error = result, error

    def __call__(self, fixture_id, *, progress_callback=None, **kw):
        self.calls += 1
        self.started.set()
        if progress_callback:
            progress_callback(3, 10)
        assert self.release.wait(20)
        if self.error:
            raise self.error
        return self.result if self.result is not None else RECORDED


def quick(**kw):
    return RunController(run_fn=lambda *a, **k: RECORDED, **kw)


def settle(c):
    assert c.wait_idle(10)


# --- admission --------------------------------------------------------------------------------------
def test_admits_one_rejects_second_then_admits_after_release():
    g = Gate()
    c = RunController(run_fn=g)
    rid = c.start("payment_retry")
    assert g.started.wait(5) and c.active_run_id == rid
    with pytest.raises(Busy) as e:
        c.start("payment_retry")
    assert e.value.active_run_id == rid and g.calls == 1          # no queue, no second run
    assert c.status(rid) == {"status": "running", "finished_executions": 3, "planned_executions": 10}
    g.release.set()
    settle(c)
    assert c.status(rid)["status"] == "completed"
    g2 = Gate()
    g2.release.set()
    c2 = RunController(run_fn=g2)
    c2.start("payment_retry")
    settle(c2)


@pytest.mark.parametrize("n", [2, 8, 32])
def test_property28_exactly_one_of_many_concurrent_requests_wins(n):
    for _ in range(5):
        g = Gate()
        c = RunController(run_fn=g)
        barrier = threading.Barrier(n)
        out: list = []

        def hit():
            barrier.wait()
            try:
                out.append(("ok", c.start("payment_retry")))
            except Busy as e:
                out.append(("busy", e.active_run_id))

        ts = [threading.Thread(target=hit) for _ in range(n)]
        [t.start() for t in ts]
        [t.join(10) for t in ts]
        winners = [x for k, x in out if k == "ok"]
        busy = [x for k, x in out if k == "busy"]
        assert len(winners) == 1 and len(busy) == n - 1 and set(busy) == set(winners)
        assert g.started.wait(5) and g.calls == 1
        g.release.set()
        settle(c)


def test_slot_is_released_only_after_the_engine_returns():
    g = Gate()
    c = RunController(run_fn=g)
    c.start("payment_retry")
    g.started.wait(5)
    time.sleep(0.1)
    assert c.active_run_id is not None
    g.release.set()
    settle(c)
    assert c.active_run_id is None


@pytest.mark.parametrize("error,reason,code", [
    (RunFailure("undeclared_requirement_marker", "undeclared requirement marker"), "undeclared requirement marker", "undeclared_requirement_marker"),
    (RuntimeError("secret /tmp/path detail"), "internal error", "internal_error"),
])
def test_failures_are_reported_without_leaking_internals_and_release_the_slot(error, reason, code):
    g = Gate(error=error)
    g.release.set()
    c = RunController(run_fn=g)
    rid = c.start("payment_retry")
    settle(c)
    st = c.status(rid)
    assert st["status"] == "failed" and st["reason"] == reason and st["error_code"] == code
    assert c.report(rid) is None and "secret" not in str(st)
    c.start("payment_retry")  # slot usable again
    settle(c)


def test_failed_report_is_kept_with_the_reason():
    import copy
    failed = copy.deepcopy(RECORDED)
    failed["run_metadata"].update(run_status="failed", failure="run deadline exceeded")
    g = Gate(result=failed)
    g.release.set()
    c = RunController(run_fn=g)
    rid = c.start("payment_retry")
    settle(c)
    assert c.status(rid)["reason"] == "run deadline exceeded" and c.status(rid)["error_code"] == "run_deadline_exceeded"
    assert rp.parse_report(c.report(rid))["run_metadata"]["failure"] == "run deadline exceeded"


def test_report_bytes_are_the_engines_canonical_serialization():
    c = quick()
    rid = c.start("payment_retry")
    settle(c)
    assert c.report(rid) == rp.serialize(RECORDED)


def test_passes_environment_and_live_evidence_source_to_the_engine():
    seen = {}

    def fn(fixture_id, **kw):
        seen.update(kw)
        return RECORDED

    c = RunController(run_fn=fn, environment_label="hosted", evaluated_source_revision="abc")
    c.start("payment_retry")
    settle(c)
    assert (seen["evidence_source"], seen["environment_label"], seen["evaluated_source_revision"]) == ("live", "hosted", "abc")


# --- termination_failed hold (design D05) ----------------------------------------------------------------
def test_slot_stays_held_after_termination_failed_until_reaper_sees_exit():
    import copy
    failed = copy.deepcopy(RECORDED)
    failed["run_metadata"].update(run_status="failed", failure="termination_failed")
    remaining = {"n": 2}

    def poll():
        remaining["n"] = max(0, remaining["n"] - 1)
        return remaining["n"]

    g = Gate(result=failed)
    g.release.set()
    c = RunController(run_fn=g, poll_unreaped=poll, reaper_interval_s=0.05)
    rid = c.start("payment_retry")
    deadline = time.monotonic() + 5
    while c.status(rid)["status"] == "running" and time.monotonic() < deadline:
        time.sleep(0.01)
    assert c.status(rid)["error_code"] == "termination_failed"
    with pytest.raises(Busy):
        c.start("payment_retry")   # still held
    settle(c)                       # the reaper eventually clears the slot
    c.start("payment_retry")
    settle(c)


# --- retention (Property 29) ----------------------------------------------------------------------------
def run_n(c, n):
    ids = []
    for _ in range(n):
        ids.append(c.start("payment_retry"))
        settle(c)
    return ids


def test_property29_at_most_five_terminal_reports_oldest_evicted_first():
    c = quick()
    ids = run_n(c, 7)
    assert c.retained_terminal_count() == 5
    assert [c.status(i) is None for i in ids] == [True, True, False, False, False, False, False]
    assert c.report(ids[0]) is None and c.report(ids[-1]) is not None


def test_sixth_terminal_run_evicts_exactly_the_oldest():
    c = quick()
    ids = run_n(c, 5)
    assert all(c.status(i) for i in ids)
    ids.append(run_n(c, 1)[0])
    assert c.status(ids[0]) is None and all(c.status(i) for i in ids[1:])


def test_size_budget_evicts_oldest_until_it_fits():
    size = len(rp.serialize(RECORDED))
    c = quick(budget_bytes=int(size * 2.5))
    ids = run_n(c, 4)
    assert c.retained_terminal_count() == 2
    assert c.status(ids[0]) is None and c.status(ids[1]) is None and c.status(ids[3])


def test_active_run_is_never_evicted():
    g = Gate()
    c = RunController(run_fn=g, max_retained=1)
    first = c.start("payment_retry")
    g.started.wait(5)
    assert c.status(first)["status"] == "running" and c.retained_terminal_count() == 0
    g.release.set()
    settle(c)
    assert c.retained_terminal_count() == 1 and c.status(first)["status"] == "completed"


def test_unknown_runs_return_none():
    c = quick()
    assert c.status("nope") is None and c.report("nope") is None


# --- fail-closed admission and memory diagnostics -----------------------------------------------------------
def test_slot_is_held_whenever_a_child_is_still_unreaped_even_after_a_plain_failure():
    exited = threading.Event()
    g = Gate(error=RunFailure("baseline_collection_error", "baseline collection error"))
    g.release.set()
    c = RunController(run_fn=g, poll_unreaped=lambda: 0 if exited.is_set() else 1, reaper_interval_s=0.05)
    rid = c.start("payment_retry")
    deadline = time.monotonic() + 5
    while c.status(rid)["status"] == "running" and time.monotonic() < deadline:
        time.sleep(0.01)
    assert c.status(rid)["status"] == "failed"
    with pytest.raises(Busy):
        c.start("payment_retry")          # a child that could not be killed is still alive: stay closed
    exited.set()
    settle(c)                             # the reaper sees the exit and reopens admission
    c.start("payment_retry")
    settle(c)


class FakeMemory:
    def __init__(self):
        self.began = 0

    def begin(self):
        self.began += 1

    def snapshot(self):
        return {"status": "ok", "lifetime_peak": {"bytes": 123}}


def test_memory_evidence_goes_into_unhashed_run_metadata_only():
    import copy
    rep = copy.deepcopy(RECORDED)
    mem = FakeMemory()
    c = RunController(run_fn=lambda *a, **k: rep, memory=mem)
    rid = c.start("payment_retry")
    settle(c)
    stored = rp.parse_report(c.report(rid))
    assert mem.began == 1
    assert stored["run_metadata"]["diagnostics"]["cgroup_memory"]["lifetime_peak"]["bytes"] == 123
    assert stored["evidence_hash"] == RECORDED["evidence_hash"]        # the measured payload is unchanged
    assert rp.compare_reports(stored, RECORDED) == ("identical", [])


def test_memory_probe_failure_never_fails_the_run():
    class Broken(FakeMemory):
        def snapshot(self):
            raise RuntimeError("boom")

    c = RunController(run_fn=lambda *a, **k: RECORDED if False else __import__("copy").deepcopy(RECORDED), memory=Broken())
    rid = c.start("payment_retry")
    settle(c)
    assert c.status(rid)["status"] == "completed"
    assert rp.parse_report(c.report(rid))["run_metadata"]["diagnostics"]["cgroup_memory"] == {"status": "error"}
