"""Backend memory evidence: the cgroup module is an exact copy of the Gate A probe's (tested there), plus wiring checks."""

from __future__ import annotations

from pathlib import Path

from ghostproof.backend import cgroup_memory as cg
from ghostproof.backend.memory import MemoryEvidence

ROOT = Path(__file__).resolve().parents[2]


def test_backend_copy_is_identical_to_the_tested_probe_module():
    assert (ROOT / "ghostproof" / "backend" / "cgroup_memory.py").read_bytes() == (ROOT / "probe" / "cgroup_memory.py").read_bytes()


def test_snapshot_reports_status_and_labels_without_a_linux_cgroup():
    m = MemoryEvidence()
    m.begin()
    out = m.snapshot()
    assert out["status"] in {"not_linux", "unsupported", "missing", "ok", "inaccessible", "malformed", "unreadable"}
    assert out["a8"]["evidence_sufficient"] is False or out["status"] == "ok"
    assert out["a8"]["limit_bytes"] == cg.A8_LIMIT_BYTES == 450_000_000


def test_on_spawn_records_only_the_first_child_and_never_raises(monkeypatch):
    m = MemoryEvidence()
    m.begin()
    calls = []

    class Fake:
        def process_membership(self, pid):
            calls.append(pid)
            return {"status": "ok", "contained": True}

    monkeypatch.setattr(cg.CgroupV2, "locate", classmethod(lambda cls, *a, **k: Fake()))
    m.on_spawn(111)
    m.on_spawn(222)
    assert calls == [111] and m._child == {"status": "ok", "contained": True}
    m.begin()
    assert m._child is None
    monkeypatch.setattr(cg.CgroupV2, "locate", classmethod(lambda cls, *a, **k: (_ for _ in ()).throw(cg.CgroupError("missing"))))
    m.on_spawn(1)
    assert m._child == {"status": "missing", "contained": False}


def test_runner_spawn_hook_receives_the_child_pid():
    from ghostproof.engine import runner
    seen = []
    runner.on_spawn = seen.append
    try:
        runner.execute({"t/test_a.py": b"def test_a():\n    pass\n"}, ["t/test_a.py::test_a"])
    finally:
        runner.on_spawn = None
    assert len(seen) == 1 and isinstance(seen[0], int)
