"""Aggregate memory evidence for Gate B (Requirement 19.5), taken from the cgroup that contains the Backend.

Read-only and standard library only (ghostproof/backend/cgroup_memory.py). The result is stored in
run_metadata.diagnostics of a live Report. Run_Metadata is outside the Evidence_Hash, so the measured payload is
unchanged. `lifetime_peak` is the cgroup's high-water mark since the cgroup was created, not a per-run value."""

from __future__ import annotations

import threading
from typing import Any

from ghostproof.backend import cgroup_memory


class MemoryEvidence:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._child: dict[str, Any] | None = None

    def begin(self) -> None:
        with self._lock:
            self._child = None

    def on_spawn(self, pid: int) -> None:
        """Called right after a pytest subprocess is launched: record whether it is in the same cgroup."""
        with self._lock:
            if self._child is not None:
                return
        try:
            result = cgroup_memory.CgroupV2.locate().process_membership(pid)
        except cgroup_memory.CgroupError as exc:
            result = {"status": exc.status, "contained": False}
        except Exception:  # noqa: BLE001
            result = {"status": "error", "contained": False}
        with self._lock:
            if self._child is None:
                self._child = result

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            child = self._child
        run = {"containment": child or {"status": "not_checked", "contained": False},
               "sampled": {"status": "not_measured", "note": "The Backend does not poll memory during a Run."}}
        return cgroup_memory.cgroup_evidence(run)
