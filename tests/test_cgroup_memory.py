"""Tests for the read-only cgroup v2 memory instrumentation (probe/cgroup_memory.py).

Everything runs against fake /proc and cgroup trees under tmp_path, so the tests behave
the same on macOS and Linux. No test writes to a real cgroup file."""

from __future__ import annotations

import os
import stat
import time

import pytest
from fastapi.testclient import TestClient

import probe.app as probe_app
from probe import cgroup_memory as cg

SERVER_PID = 4242
CHILD_PID = 4343
MB = 1_000_000


class Tree:
    """A fake /proc plus a fake cgroup2 mount."""

    def __init__(self, root, membership="/", mount_root="/"):
        self.proc = root / "proc"
        self.mount = root / "sys-fs-cgroup"
        self.membership = membership
        sub = [p for p in membership.split("/") if p]
        mr = [p for p in mount_root.split("/") if p]
        self.dir = self.mount.joinpath(*sub[len(mr):])
        self.dir.mkdir(parents=True)
        (self.proc / "self").mkdir(parents=True)
        (self.proc / "self" / "mountinfo").write_text(
            "22 1 0:5 / /proc rw - proc proc rw\n"
            f"35 30 0:30 {mount_root} {self.mount} rw,nosuid - cgroup2 cgroup2 rw\n"
        )
        self.set_proc(SERVER_PID, membership)
        self.set_proc(CHILD_PID, membership)
        self.write("memory.current", "100000000\n")
        self.write("memory.peak", "200000000\n")
        self.write("memory.max", "536870912\n")
        self.write("memory.events", "low 0\nhigh 0\nmax 0\noom 0\noom_kill 0\n")
        self.write("cgroup.procs", f"{SERVER_PID}\n{CHILD_PID}\n")

    def set_proc(self, pid, membership):
        d = self.proc / str(pid)
        d.mkdir(exist_ok=True)
        (d / "cgroup").write_text(f"0::{membership}\n")

    def write(self, name, text):
        (self.dir / name).write_text(text)


@pytest.fixture(autouse=True)
def _pid(monkeypatch):
    monkeypatch.setattr(os, "getpid", lambda: SERVER_PID)


@pytest.fixture
def tree(tmp_path):
    return Tree(tmp_path)


def _run(tree, contained=True):
    return {
        "containment": cg.CgroupV2.locate(str(tree.proc)).process_membership(CHILD_PID)
        if contained else {"status": "ok", "contained": False},
        "sampled": {"status": "ok", "samples": 3, "max_current_bytes": 150 * MB},
    }


# --- valid ---------------------------------------------------------------------
def test_valid_measurements_and_labels(tree):
    out = cg.cgroup_evidence(_run(tree), proc_root=str(tree.proc))
    assert out["status"] == "ok" and out["version"] == "v2"
    assert out["current"]["bytes"] == 100 * MB and out["current"]["kind"] == "instantaneous"
    lp = out["lifetime_peak"]
    assert lp["bytes"] == 200 * MB and lp["kind"] == "cgroup_lifetime_peak"
    assert lp["per_request"] is False and "not per request" in lp["note"]
    assert out["limit"]["bytes"] == 536870912 and out["limit"]["unlimited"] is False
    assert out["events"]["value"]["oom_kill"] == 0
    assert out["sampled"]["max_current_bytes"] == 150 * MB
    assert out["server_containment"]["contained"] is True
    assert out["child_containment"]["contained"] is True
    assert out["counters_reset"] is False
    a8 = out["a8"]
    assert a8["evidence_sufficient"] is True and a8["lifetime_peak_below_limit"] is True
    assert a8["limit_bytes"] == 450_000_000 and a8["reasons_insufficient"] == []


def test_memory_max_literal_max_means_unlimited(tree):
    tree.write("memory.max", "max\n")
    out = cg.cgroup_evidence(_run(tree), proc_root=str(tree.proc))
    assert out["limit"]["unlimited"] is True and out["limit"]["bytes"] is None


def test_nested_cgroup_and_mount_root_prefix(tmp_path):
    t = Tree(tmp_path, membership="/kubepods/pod1/c1", mount_root="/kubepods")
    out = cg.cgroup_evidence(_run(t), proc_root=str(t.proc))
    assert out["status"] == "ok" and out["at_namespace_root"] is False
    assert out["a8"]["evidence_sufficient"] is True


def test_no_absolute_paths_or_raw_membership_in_output(tmp_path):
    t = Tree(tmp_path, membership="/kubepods/secret-pod-id/c1", mount_root="/")
    text = repr(cg.cgroup_evidence(_run(t), proc_root=str(t.proc)))
    assert str(tmp_path) not in text and "secret-pod-id" not in text
    assert len(cg.cgroup_evidence(_run(t), proc_root=str(t.proc))["cgroup_id"]) == 12


# --- A8 decision logic -----------------------------------------------------------
@pytest.mark.parametrize("peak,ok", [(449_999_999, True), (450_000_000, False), (500 * MB, False)])
def test_limit_boundary_is_strictly_below(tree, peak, ok):
    tree.write("memory.peak", f"{peak}\n")
    a8 = cg.cgroup_evidence(_run(tree), proc_root=str(tree.proc))["a8"]
    assert a8["lifetime_peak_below_limit"] is ok and a8["evidence_sufficient"] is ok


def test_oom_kill_makes_evidence_insufficient(tree):
    tree.write("memory.events", "low 0\nhigh 0\nmax 3\noom 1\noom_kill 1\n")
    a8 = cg.cgroup_evidence(_run(tree), proc_root=str(tree.proc))["a8"]
    assert a8["evidence_sufficient"] is False
    assert any("oom_kill" in r for r in a8["reasons_insufficient"])


def test_events_without_oom_kill_counter_is_insufficient(tree):
    tree.write("memory.events", "low 0\nhigh 0\nmax 0\n")
    a8 = cg.cgroup_evidence(_run(tree), proc_root=str(tree.proc))["a8"]
    assert a8["evidence_sufficient"] is False


def test_peak_below_current_is_flagged_inconsistent(tree):
    tree.write("memory.peak", "50000000\n")
    a8 = cg.cgroup_evidence(_run(tree), proc_root=str(tree.proc))["a8"]
    assert a8["evidence_sufficient"] is False
    assert any("inconsistent" in r for r in a8["reasons_insufficient"])


def test_no_child_check_is_insufficient(tree):
    out = cg.cgroup_evidence(None, proc_root=str(tree.proc))
    assert out["child_containment"]["status"] == "not_applicable"
    assert out["sampled"]["status"] == "not_applicable"
    assert out["a8"]["evidence_sufficient"] is False


def test_child_outside_cgroup_is_detected(tree):
    tree.set_proc(CHILD_PID, "/elsewhere")
    child = cg.CgroupV2.locate(str(tree.proc)).process_membership(CHILD_PID)
    assert child["proc_cgroup_matches"] is False and child["contained"] is False
    out = cg.cgroup_evidence({"containment": child, "sampled": {}}, proc_root=str(tree.proc))
    assert out["a8"]["evidence_sufficient"] is False


def test_child_not_listed_in_cgroup_procs_is_detected(tree):
    tree.write("cgroup.procs", f"{SERVER_PID}\n")
    child = cg.CgroupV2.locate(str(tree.proc)).process_membership(CHILD_PID)
    assert child["listed_in_cgroup_procs"] is False and child["contained"] is False


# --- missing ---------------------------------------------------------------------
@pytest.mark.parametrize("name,field", [
    ("memory.peak", "lifetime_peak"), ("memory.current", "current"),
    ("memory.max", "limit"), ("memory.events", "events"),
])
def test_missing_file_is_reported_explicitly(tree, name, field):
    (tree.dir / name).unlink()
    out = cg.cgroup_evidence(_run(tree), proc_root=str(tree.proc))
    assert out["status"] == "ok" and out[field]["status"] == "missing"
    assert out["a8"]["evidence_sufficient"] is (name == "memory.max")  # max is informational


def test_no_cgroup2_mount_reports_unsupported(tree):
    (tree.proc / "self" / "mountinfo").write_text(
        "40 30 0:35 / /sys/fs/cgroup/memory rw - cgroup cgroup rw,memory\n")
    out = cg.cgroup_evidence(None, proc_root=str(tree.proc))
    assert out["status"] == "unsupported" and "v1" in out["reason"]
    assert out["a8"]["evidence_sufficient"] is False


def test_missing_membership_line_reports_missing(tree):
    (tree.proc / str(SERVER_PID) / "cgroup").write_text("12:memory:/legacy\n")
    assert cg.cgroup_evidence(None, proc_root=str(tree.proc))["status"] == "missing"


def test_missing_cgroup_directory(tmp_path):
    t = Tree(tmp_path, membership="/a")
    t.set_proc(SERVER_PID, "/gone")
    assert cg.cgroup_evidence(None, proc_root=str(t.proc))["status"] == "missing"


def test_not_linux_is_reported(monkeypatch):
    monkeypatch.setattr(cg.sys, "platform", "darwin")
    out = cg.cgroup_evidence(None)
    assert out["status"] == "not_linux" and out["a8"]["evidence_sufficient"] is False


# --- malformed -------------------------------------------------------------------
@pytest.mark.parametrize("name,text", [
    ("memory.peak", "abc\n"), ("memory.peak", "-5\n"), ("memory.peak", "1e9\n"),
    ("memory.peak", "\n"), ("memory.peak", "12 34\n"), ("memory.peak", "\xff\xfe"),
    ("memory.current", "max\n"),
])
def test_malformed_numbers_are_reported_not_used(tree, name, text):
    tree.write(name, text)
    out = cg.cgroup_evidence(_run(tree), proc_root=str(tree.proc))
    field = "lifetime_peak" if name == "memory.peak" else "current"
    assert out[field]["status"] == "malformed" and out[field]["bytes"] is None
    assert out["a8"]["evidence_sufficient"] is False


@pytest.mark.parametrize("text", ["", "low\n", "low x\n", "low 1 2\n", "bad-key 1\n"])
def test_malformed_events(tree, text):
    tree.write("memory.events", text)
    assert cg.cgroup_evidence(_run(tree), proc_root=str(tree.proc))["events"]["status"] == "malformed"


def test_malformed_memory_max(tree):
    tree.write("memory.max", "lots\n")
    assert cg.cgroup_evidence(_run(tree), proc_root=str(tree.proc))["limit"]["status"] == "malformed"


@pytest.mark.parametrize("membership", ["relative/path", "/a/../../etc", "/a/./b"])
def test_malformed_or_traversing_membership_is_rejected(tree, membership):
    (tree.proc / str(SERVER_PID) / "cgroup").write_text(f"0::{membership}\n")
    out = cg.cgroup_evidence(None, proc_root=str(tree.proc))
    assert out["status"] == "malformed"


def test_deleted_cgroup_membership_is_rejected(tree):
    (tree.proc / str(SERVER_PID) / "cgroup").write_text("0::/x (deleted)\n")
    assert cg.cgroup_evidence(None, proc_root=str(tree.proc))["status"] == "malformed"


def test_symlink_escape_is_rejected(tmp_path):
    t = Tree(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    (t.mount / "link").symlink_to(outside)
    t.set_proc(SERVER_PID, "/link")
    assert cg.cgroup_evidence(None, proc_root=str(t.proc))["status"] == "malformed"


def test_membership_outside_mounted_subtree_is_inaccessible(tmp_path):
    t = Tree(tmp_path, membership="/kubepods/p", mount_root="/kubepods")
    t.set_proc(SERVER_PID, "/other/p")
    assert cg.cgroup_evidence(None, proc_root=str(t.proc))["status"] == "inaccessible"


# --- inaccessible ----------------------------------------------------------------
def test_permission_denied_is_reported_as_inaccessible(tree, monkeypatch):
    real_open = os.open

    def deny(path, flags, *a, **k):
        if str(path).endswith("memory.peak"):
            raise PermissionError(13, "denied")
        return real_open(path, flags, *a, **k)

    monkeypatch.setattr(cg.os, "open", deny)
    out = cg.cgroup_evidence(_run(tree), proc_root=str(tree.proc))
    assert out["lifetime_peak"]["status"] == "inaccessible"
    assert out["lifetime_peak"]["bytes"] is None
    assert out["a8"]["evidence_sufficient"] is False
    assert any("inaccessible" in r for r in out["a8"]["reasons_insufficient"])


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignores file modes")
def test_real_unreadable_file_is_inaccessible(tree):
    p = tree.dir / "memory.peak"
    p.chmod(0)
    try:
        out = cg.cgroup_evidence(_run(tree), proc_root=str(tree.proc))
    finally:
        p.chmod(stat.S_IRUSR | stat.S_IWUSR)
    assert out["lifetime_peak"]["status"] == "inaccessible"


def test_unexpected_errors_never_raise(tree, monkeypatch):
    monkeypatch.setattr(cg.CgroupV2, "snapshot", lambda self: 1 / 0)
    out = cg.cgroup_evidence(None, proc_root=str(tree.proc))
    assert out["status"] == "error" and out["a8"]["evidence_sufficient"] is False


# --- read-only guarantee ---------------------------------------------------------
def test_only_read_only_opens_and_files_unchanged(tree, monkeypatch):
    flags_seen = []
    real_open = os.open

    def spy(path, flags, *a, **k):
        flags_seen.append(flags)
        return real_open(path, flags, *a, **k)

    before = {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in tree.dir.iterdir()}
    monkeypatch.setattr(cg.os, "open", spy)
    cg.cgroup_evidence(_run(tree), proc_root=str(tree.proc))
    sampler = cg.RunSampler(cg.CgroupV2.locate(str(tree.proc)), CHILD_PID, interval_s=0.01)
    sampler.start()
    sampler.stop()
    assert flags_seen
    assert all(f & os.O_ACCMODE == os.O_RDONLY for f in flags_seen)
    assert not any(f & (os.O_CREAT | os.O_TRUNC | os.O_APPEND) for f in flags_seen)
    after = {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in tree.dir.iterdir()}
    assert before == after


def test_reads_only_fixed_file_names(tree, monkeypatch):
    names = set()
    real_open = os.open

    def spy(path, flags, *a, **k):
        if str(path).startswith(str(tree.dir)):
            names.add(os.path.basename(str(path)))
        return real_open(path, flags, *a, **k)

    monkeypatch.setattr(cg.os, "open", spy)
    cg.cgroup_evidence(_run(tree), proc_root=str(tree.proc))
    assert names <= {"memory.current", "memory.peak", "memory.max", "memory.events", "cgroup.procs"}


# --- sampler ---------------------------------------------------------------------
def test_sampler_tracks_maximum_current_and_labels_it(tree):
    sampler = cg.RunSampler(cg.CgroupV2.locate(str(tree.proc)), CHILD_PID, interval_s=0.01)
    sampler.start()
    tree.write("memory.current", "300000000\n")
    time.sleep(0.15)
    tree.write("memory.current", "120000000\n")
    time.sleep(0.05)
    s = sampler.stop()
    assert s["containment"]["contained"] is True
    assert s["sampled"]["status"] == "ok" and s["sampled"]["samples"] >= 2
    assert s["sampled"]["max_current_bytes"] == 300 * MB
    assert "lower bound" in s["sampled"]["note"]


def test_sampler_reports_failure_instead_of_inventing_values(tree):
    (tree.dir / "memory.current").unlink()
    sampler = cg.RunSampler(cg.CgroupV2.locate(str(tree.proc)), CHILD_PID, interval_s=0.01)
    sampler.start()
    s = sampler.stop()
    assert s["sampled"]["status"] == "missing" and s["sampled"]["max_current_bytes"] is None


# --- integration with the probe app ------------------------------------------------
def test_probe_responses_keep_existing_fields_and_add_cgroup(tmp_path, monkeypatch):
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    c = TestClient(probe_app.app)
    body = c.post("/probe/pass").json()
    mem = body["memory"]
    for key in ("own_process_rss_bytes", "own_process_peak_rss_bytes", "child_maxrss_cumulative_bytes",
                "child_maxrss_note", "aggregate_peak_memory_measured", "aggregate_peak_memory_note"):
        assert key in mem
    assert mem["aggregate_peak_memory_measured"] is False
    assert "cgroup" in mem and "status" in mem["cgroup"]
    assert "_cgroup_run" not in body
    assert body["outcome"] == "pass" and body["temp_dir_removed"] is True
    info = c.get("/probe/info").json()["memory"]
    assert info["cgroup"]["status"] != "ok" or info["cgroup"]["child_containment"]["status"] == "not_applicable"
    assert info["cgroup"]["a8"]["evidence_sufficient"] is False  # no subprocess on /probe/info


def test_sampler_start_failure_does_not_affect_probe(tmp_path, monkeypatch):
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    monkeypatch.setattr(probe_app.sys, "platform", "linux")
    monkeypatch.setattr(probe_app.cgroup_memory.CgroupV2, "locate",
                        classmethod(lambda cls, *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))))
    body = TestClient(probe_app.app).post("/probe/pass").json()
    assert body["outcome"] == "pass" and body["temp_dir_removed"] is True
