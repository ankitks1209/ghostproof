"""Run_Controller: atomic single-Run admission and bounded in-memory retention (Requirements 15.1 to 15.12).

No FastAPI import: the engine and this controller work without the web framework."""

from __future__ import annotations

import threading
import time
import uuid
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from ghostproof.engine import config, report as report_mod, runner
from ghostproof.engine.markers import RunFailure
from ghostproof.engine.run import UnknownFixture, run_fixture

MAX_RETAINED_REPORTS = 5
RETENTION_BUDGET_BYTES = 25 * 1024 * 1024   # provisional (Gate B)


class Busy(Exception):
    """A Run is already active."""

    def __init__(self, active_run_id: str) -> None:
        super().__init__(active_run_id)
        self.active_run_id = active_run_id


@dataclass
class RunRecord:
    run_id: str
    fixture_id: str
    status: str = "running"                  # running | completed | failed
    finished_executions: int = 0
    planned_executions: int = 0
    reason: str | None = None
    error_code: str | None = None
    report_bytes: bytes | None = None
    terminal_seq: int = 0
    started: float = field(default_factory=time.monotonic)


class RunController:
    def __init__(
        self,
        run_fn: Callable[..., dict] = run_fixture,
        *,
        environment_label: str = "hosted",
        evaluated_source_revision: str | None = None,
        max_retained: int = MAX_RETAINED_REPORTS,
        budget_bytes: int = RETENTION_BUDGET_BYTES,
        poll_unreaped: Callable[[], int] = runner.poll_unreaped,
        memory: Any = None,
        reaper_interval_s: float = 2.0,
    ) -> None:
        self._run_fn = run_fn
        self._label = environment_label
        self._revision = evaluated_source_revision
        self._max, self._budget = max_retained, budget_bytes
        self._poll_unreaped, self._reaper_interval = poll_unreaped, reaper_interval_s
        self._memory = memory   # optional: begin() before a Run, snapshot() after it
        self._lock = threading.Lock()
        self._active: str | None = None
        self._held = False
        self._runs: OrderedDict[str, RunRecord] = OrderedDict()
        self._seq = 0

    # -- admission ---------------------------------------------------------------------------------
    def start(self, fixture_id: str) -> str:
        """Compare-and-set under the lock: exactly one concurrent caller wins, the rest get Busy (15.9)."""
        with self._lock:
            if self._active is not None:
                raise Busy(self._active)
            run_id = str(uuid.uuid4())
            self._active = run_id
            self._runs[run_id] = RunRecord(run_id, fixture_id)
        threading.Thread(target=self._work, args=(run_id, fixture_id), daemon=True, name=f"run-{run_id[:8]}").start()
        return run_id

    @property
    def active_run_id(self) -> str | None:
        with self._lock:
            return self._active

    # -- worker ------------------------------------------------------------------------------------
    def _progress(self, run_id: str) -> Callable[[int, int], None]:
        def cb(finished: int, planned: int) -> None:
            with self._lock:
                rec = self._runs.get(run_id)
                if rec:
                    rec.finished_executions, rec.planned_executions = finished, planned
        return cb

    def _work(self, run_id: str, fixture_id: str) -> None:
        status, reason, code, data, hold = "failed", "internal error", "internal_error", None, False
        try:
            if self._memory is not None:
                self._memory.begin()
            rep = self._run_fn(fixture_id, environment_label=self._label, evidence_source="live",
                               progress_callback=self._progress(run_id), evaluated_source_revision=self._revision)
            meta = rep["run_metadata"]
            if self._memory is not None:
                # Gate B evidence. Run_Metadata is outside the Evidence_Hash, so this never changes the measured payload.
                try:
                    meta["diagnostics"]["cgroup_memory"] = self._memory.snapshot()
                except Exception:  # noqa: BLE001 - evidence only
                    meta["diagnostics"]["cgroup_memory"] = {"status": "error"}
            data = report_mod.serialize(rep)
            status, reason, code = meta["run_status"], meta["failure"], None
            if status == "failed":
                code = "termination_failed" if reason == "termination_failed" else (
                    "run_deadline_exceeded" if reason == "run deadline exceeded" else "run_failed")
                hold = reason == "termination_failed"
        except RunFailure as exc:
            status, reason, code = "failed", exc.reason, exc.error_code
        except UnknownFixture:
            status, reason, code = "failed", "unknown fixture", "not_found"
        except report_mod.ReportError as exc:
            status, reason, code = "failed", exc.reason, exc.code
        except Exception:  # noqa: BLE001 - never leak internals; the slot is released in finally
            status, reason, code = "failed", "internal error", "internal_error"
        finally:
            # Fail closed: any child that survived SIGKILL keeps the slot held, however the Run ended.
            hold = hold or self._poll_unreaped() > 0
            with self._lock:
                rec = self._runs[run_id]
                rec.status, rec.reason, rec.error_code, rec.report_bytes = status, reason, code, data
                self._seq += 1
                rec.terminal_seq = self._seq
                self._evict_locked()
                if hold:
                    self._held = True
                else:
                    self._active = None
            if self._held:
                threading.Thread(target=self._reap, daemon=True, name="reaper").start()

    def _reap(self) -> None:
        """Keep the slot until every child that could not be killed has exited (design D05)."""
        while self._poll_unreaped() > 0:
            time.sleep(self._reaper_interval)
        with self._lock:
            self._held = False
            self._active = None

    # -- retention ---------------------------------------------------------------------------------
    def _evict_locked(self) -> None:
        def terminal() -> list[RunRecord]:
            return sorted((r for r in self._runs.values() if r.status != "running"), key=lambda r: r.terminal_seq)

        while True:
            t = terminal()
            retained = [r for r in t if r.report_bytes is not None]
            total = sum(len(r.report_bytes) for r in retained)  # type: ignore[arg-type]
            if len(t) > self._max or (total > self._budget and len(t) > 0):
                del self._runs[t[0].run_id]   # oldest terminal first; an active Run is never evicted (15.12)
            else:
                break

    # -- queries -----------------------------------------------------------------------------------
    def status(self, run_id: str) -> dict[str, Any] | None:
        with self._lock:
            rec = self._runs.get(run_id)
            if rec is None:
                return None
            out: dict[str, Any] = {"status": rec.status, "finished_executions": rec.finished_executions,
                                   "planned_executions": rec.planned_executions}
            if rec.status == "failed":
                out["reason"] = rec.reason
                out["error_code"] = rec.error_code
            return out

    def report(self, run_id: str) -> bytes | None:
        with self._lock:
            rec = self._runs.get(run_id)
            return rec.report_bytes if rec else None

    def retained_terminal_count(self) -> int:
        with self._lock:
            return sum(1 for r in self._runs.values() if r.status != "running")

    def wait_idle(self, timeout: float = 30.0) -> bool:
        """Test helper: block until no Run is active."""
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if self.active_run_id is None:
                return True
            time.sleep(0.01)
        return False
