"""Read-only Linux cgroup v2 memory evidence for the Gate A probe (standard library only).

Purpose: an aggregate (server plus subprocesses) memory figure that does not depend on
the host dashboard. It reads a fixed set of files from the cgroup that contains this
process and never writes, resets, creates or follows request input.

What the numbers mean (they are different things and are labelled as such):

* ``current``        memory.current read once, after the child was reaped. Instantaneous.
* ``lifetime_peak``  memory.peak: high-water mark of the whole cgroup since the cgroup
                     was created (kernel 5.19 or later). It covers server and all
                     subprocesses, includes page cache, and is NOT a per-request value.
* ``sampled``        maximum memory.current seen by a polling thread while one probe
                     subprocess ran. A lower bound on the true peak; it can miss spikes.

Kernel counters are never reset: every file is opened read-only.

Scope limits: cgroup v1 is not supported (reported as such). Absolute host paths are
never returned; the cgroup is identified by a short hash only.
"""

from __future__ import annotations

import hashlib
import os
import sys
import threading
from typing import Any

# Acceptance limit for Gate A row A8 (decimal megabytes, as approved).
A8_LIMIT_BYTES = 450_000_000

SAMPLE_INTERVAL_S = 0.05
_SMALL_CAP = 4096          # memory.* files are a few bytes to a few hundred bytes
_PROCS_CAP = 256 * 1024    # cgroup.procs cap
_MAX_EVENT_KEYS = 16

# The only files ever read below the cgroup directory. Nothing request-controlled.
_MEMORY_FILES = ("memory.current", "memory.peak", "memory.max", "memory.events")
_PROCS_FILE = "cgroup.procs"

LIFETIME_PEAK_NOTE = (
    "memory.peak is the lifetime high-water mark of the whole cgroup (server, all "
    "subprocesses and page cache) since the cgroup was created. It is not per request "
    "and not a per-process value. Kernel counters are never reset by this probe."
)
SAMPLED_NOTE = (
    "Maximum memory.current seen by polling while one subprocess ran. It is a lower "
    "bound on the true peak and can miss short spikes."
)
CURRENT_NOTE = "memory.current read once after the subprocess was reaped. Instantaneous."


class CgroupError(Exception):
    """Carries a machine-readable status: missing, inaccessible, malformed, unreadable."""

    def __init__(self, status: str) -> None:
        super().__init__(status)
        self.status = status


# --- Low-level read-only access ---------------------------------------------
def _read_small(path: str, cap: int = _SMALL_CAP) -> bytes:
    """Read at most ``cap`` bytes from ``path``, read-only. Raises CgroupError."""
    flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0)
    try:
        fd = os.open(path, flags)
    except FileNotFoundError:
        raise CgroupError("missing") from None
    except PermissionError:
        raise CgroupError("inaccessible") from None
    except OSError:
        raise CgroupError("unreadable") from None
    try:
        return os.read(fd, cap + 1)[:cap]
    except PermissionError:
        raise CgroupError("inaccessible") from None
    except OSError:
        raise CgroupError("unreadable") from None
    finally:
        os.close(fd)


def _parse_int(raw: bytes) -> int:
    try:
        text = raw.decode("ascii").strip()
    except UnicodeDecodeError:
        raise CgroupError("malformed") from None
    if not text.isascii() or not text.isdigit():
        raise CgroupError("malformed")
    return int(text)


def _parse_max(raw: bytes) -> int | str:
    try:
        text = raw.decode("ascii").strip()
    except UnicodeDecodeError:
        raise CgroupError("malformed") from None
    if text == "max":
        return "max"
    if text.isascii() and text.isdigit():
        return int(text)
    raise CgroupError("malformed")


def _parse_events(raw: bytes) -> dict[str, int]:
    try:
        lines = raw.decode("ascii").splitlines()
    except UnicodeDecodeError:
        raise CgroupError("malformed") from None
    counters: dict[str, int] = {}
    for line in lines:
        parts = line.split()
        if not parts:
            continue
        if len(parts) != 2 or not parts[1].isascii() or not parts[1].isdigit():
            raise CgroupError("malformed")
        if not parts[0].replace("_", "").isalnum() or len(counters) >= _MAX_EVENT_KEYS:
            raise CgroupError("malformed")
        counters[parts[0]] = int(parts[1])
    if not counters:
        raise CgroupError("malformed")
    return counters


def _entry(reader, parser) -> dict[str, Any]:
    try:
        return {"status": "ok", "value": parser(reader())}
    except CgroupError as exc:
        return {"status": exc.status, "value": None}


# --- Locating the cgroup -----------------------------------------------------
def _unescape_mount(field: str) -> str:
    # mountinfo escapes space, tab, newline and backslash as octal.
    out, i = [], 0
    while i < len(field):
        if field[i] == "\\" and i + 3 < len(field) and field[i + 1 : i + 4].isdigit():
            out.append(chr(int(field[i + 1 : i + 4], 8)))
            i += 4
        else:
            out.append(field[i])
            i += 1
    return "".join(out)


def _parse_cgroup2_mount(mountinfo: str) -> tuple[str, str] | None:
    """Return (mount_root, mount_point) of the first cgroup2 mount, or None."""
    for line in mountinfo.splitlines():
        left, sep, right = line.partition(" - ")
        if not sep:
            continue
        fs_fields = right.split()
        pre = left.split()
        if len(pre) >= 5 and fs_fields and fs_fields[0] == "cgroup2":
            return _unescape_mount(pre[3]), _unescape_mount(pre[4])
    return None


def _parse_v2_membership(cgroup_text: str) -> str:
    """Return the cgroup v2 path from /proc/<pid>/cgroup ('0::/path')."""
    for line in cgroup_text.splitlines():
        if line.startswith("0::"):
            path = line[3:]
            if path.endswith(" (deleted)"):
                raise CgroupError("malformed")
            return path
    raise CgroupError("missing")


def _safe_dir(mount_root: str, mount_point: str, membership: str) -> str:
    """Map a membership path to a directory below the mount point, or raise."""
    if not membership.startswith("/") or "\x00" in membership:
        raise CgroupError("malformed")
    parts = [p for p in membership.split("/") if p]
    if any(p in (".", "..") for p in parts):
        raise CgroupError("malformed")
    root_parts = [p for p in mount_root.split("/") if p]
    if parts[: len(root_parts)] != root_parts:
        # The process lives outside the subtree that is mounted here.
        raise CgroupError("inaccessible")
    rel = parts[len(root_parts):]
    base = os.path.realpath(mount_point)
    target = os.path.realpath(os.path.join(base, *rel))
    if os.path.commonpath([base, target]) != base:
        raise CgroupError("malformed")
    return target


def _fingerprint(membership: str) -> str:
    return hashlib.sha256(membership.encode("utf-8", "replace")).hexdigest()[:12]


class CgroupV2:
    """The cgroup v2 directory that contains this process (read-only handle)."""

    def __init__(self, directory: str, membership: str, proc_root: str, pid: int) -> None:
        self._dir = directory
        self._membership = membership
        self._proc_root = proc_root
        self.pid = pid
        self.fingerprint = _fingerprint(membership)
        self.at_namespace_root = membership == "/"

    # -- discovery --
    @classmethod
    def locate(cls, proc_root: str = "/proc", pid: int | None = None) -> "CgroupV2":
        """Resolve the cgroup of ``pid`` (default: this process). Raises CgroupError.

        ``unsupported`` means no cgroup v2 mount is visible (for example cgroup v1)."""
        if pid is None:
            pid = os.getpid()
        mountinfo = _read_small(os.path.join(proc_root, "self", "mountinfo"), 1 << 20)
        mount = _parse_cgroup2_mount(mountinfo.decode("utf-8", "replace"))
        if mount is None:
            raise CgroupError("unsupported")
        membership = _parse_v2_membership(
            _read_small(os.path.join(proc_root, str(pid), "cgroup")).decode("utf-8", "replace")
        )
        directory = _safe_dir(mount[0], mount[1], membership)
        if not os.path.isdir(directory):
            raise CgroupError("missing")
        return cls(directory, membership, proc_root, pid)

    # -- membership --
    def process_membership(self, pid: int) -> dict[str, Any]:
        """Is ``pid`` in this cgroup? Checks /proc/<pid>/cgroup and cgroup.procs."""
        res: dict[str, Any] = {"status": "ok", "proc_cgroup_matches": None, "listed_in_cgroup_procs": None}
        try:
            theirs = _parse_v2_membership(
                _read_small(os.path.join(self._proc_root, str(pid), "cgroup")).decode("utf-8", "replace")
            )
            res["proc_cgroup_matches"] = theirs == self._membership
        except CgroupError as exc:
            res["status"] = exc.status
        try:
            raw = _read_small(os.path.join(self._dir, _PROCS_FILE), _PROCS_CAP)
            pids = {int(tok) for tok in raw.decode("ascii").split()}
            res["listed_in_cgroup_procs"] = pid in pids
        except (CgroupError, ValueError, UnicodeDecodeError) as exc:
            res["listed_in_cgroup_procs"] = None
            if res["status"] == "ok":
                res["status"] = exc.status if isinstance(exc, CgroupError) else "malformed"
        res["contained"] = bool(res["proc_cgroup_matches"] and res["listed_in_cgroup_procs"])
        return res

    # -- measurements --
    def read_current(self) -> int:
        return _parse_int(_read_small(os.path.join(self._dir, "memory.current")))

    def snapshot(self) -> dict[str, dict[str, Any]]:
        """Read current, then peak (so peak >= current must hold), max and events."""
        d = self._dir
        return {
            "current": _entry(lambda: _read_small(os.path.join(d, "memory.current")), _parse_int),
            "peak": _entry(lambda: _read_small(os.path.join(d, "memory.peak")), _parse_int),
            "max": _entry(lambda: _read_small(os.path.join(d, "memory.max")), _parse_max),
            "events": _entry(lambda: _read_small(os.path.join(d, "memory.events")), _parse_events),
        }


# --- Sampler -----------------------------------------------------------------
class RunSampler:
    """Polls memory.current while one subprocess runs and checks its containment once.

    Observation only: it never signals, moves or limits any process."""

    def __init__(self, cg: CgroupV2, child_pid: int, interval_s: float = SAMPLE_INTERVAL_S) -> None:
        self._cg = cg
        self._pid = child_pid
        self._interval = interval_s
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self.samples = 0
        self.max_current: int | None = None
        self.error: str | None = None
        self.containment: dict[str, Any] = {"status": "not_checked", "contained": False}

    def start(self) -> None:
        # Check containment first: the child is a zombie at worst, so /proc still has it.
        try:
            self.containment = self._cg.process_membership(self._pid)
        except Exception:  # noqa: BLE001 - evidence only
            self.containment = {"status": "error", "contained": False}
        self._thread.start()

    def _run(self) -> None:
        while True:
            try:
                value = self._cg.read_current()
                self.samples += 1
                if self.max_current is None or value > self.max_current:
                    self.max_current = value
            except CgroupError as exc:
                self.error = exc.status
            except Exception:  # noqa: BLE001
                self.error = "error"
            if self._stop.wait(self._interval):
                return

    def stop(self) -> dict[str, Any]:
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout=1)
        return self.summary()

    def summary(self) -> dict[str, Any]:
        return {
            "containment": self.containment,
            "sampled": {
                "status": "ok" if self.samples else (self.error or "no_samples"),
                "interval_s": self._interval,
                "samples": self.samples,
                "max_current_bytes": self.max_current,
                "note": SAMPLED_NOTE,
            },
        }


# --- Report ------------------------------------------------------------------
def _unavailable(status: str, reason: str) -> dict[str, Any]:
    return {
        "status": status,
        "reason": reason,
        "a8": {
            "limit_bytes": A8_LIMIT_BYTES,
            "evidence_sufficient": False,
            "reasons_insufficient": [reason],
        },
    }


def _evaluate_a8(
    server: dict[str, Any], child: dict[str, Any] | None, snap: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    """Conditions under which the lifetime peak is conservative aggregate evidence."""
    reasons: list[str] = []
    peak = snap["peak"]["value"] if snap["peak"]["status"] == "ok" else None
    current = snap["current"]["value"] if snap["current"]["status"] == "ok" else None
    events = snap["events"]["value"] if snap["events"]["status"] == "ok" else None

    if not server.get("contained"):
        reasons.append("server process containment not verified")
    if child is None:
        reasons.append("subprocess containment not checked (only a probe POST runs one)")
    elif not child.get("contained"):
        reasons.append("subprocess containment not verified")
    if peak is None:
        reasons.append(f"memory.peak {snap['peak']['status']}")
    if current is None:
        reasons.append(f"memory.current {snap['current']['status']}")
    if peak is not None and current is not None and peak < current:
        reasons.append("inconsistent: memory.peak below memory.current")
    if events is None:
        reasons.append(f"memory.events {snap['events']['status']}")
    elif "oom_kill" not in events:
        reasons.append("memory.events has no oom_kill counter")
    elif events["oom_kill"] > 0:
        reasons.append("oom_kill events recorded in this cgroup")
    below = None if peak is None else peak < A8_LIMIT_BYTES
    if below is False:
        reasons.append("lifetime peak is not below the limit")
    return {
        "limit_bytes": A8_LIMIT_BYTES,
        "limit_note": "450 MB = 450,000,000 bytes (decimal).",
        "lifetime_peak_below_limit": below,
        "evidence_sufficient": not reasons,
        "reasons_insufficient": reasons,
        "note": (
            "Evidence is sufficient only when the cgroup is verified to contain the "
            "server and the probe subprocess, memory.peak and memory.events are readable, "
            "no OOM kill is recorded and the lifetime peak is below the limit. A human "
            "still decides row A8."
        ),
    }


def cgroup_evidence(
    run: dict[str, Any] | None = None,
    proc_root: str = "/proc",
) -> dict[str, Any]:
    """Build the ``memory.cgroup`` object. Never raises.

    ``run`` is the RunSampler summary for the probe subprocess just executed (or None,
    for example on /probe/info)."""
    try:
        if not sys.platform.startswith("linux") and proc_root == "/proc":
            return _unavailable("not_linux", "not running on Linux")
        try:
            cg = CgroupV2.locate(proc_root)
        except CgroupError as exc:
            reason = {
                "unsupported": "no cgroup v2 mount visible (cgroup v1 is not supported)",
                "missing": "cgroup v2 membership or directory not found",
                "inaccessible": "cgroup is not accessible from this process",
                "malformed": "cgroup membership data is malformed",
                "unreadable": "cgroup membership data could not be read",
            }.get(exc.status, "cgroup could not be resolved")
            return _unavailable(exc.status, reason)

        server = cg.process_membership(cg.pid)
        snap = cg.snapshot()
        child = run["containment"] if run else None
        out: dict[str, Any] = {
            "status": "ok",
            "version": "v2",
            "cgroup_id": cg.fingerprint,
            "cgroup_id_note": "First 12 hex of SHA-256 of the cgroup path. The path itself is not exposed.",
            "at_namespace_root": cg.at_namespace_root,
            "server_containment": server,
            "child_containment": child if child is not None else {"status": "not_applicable", "contained": False},
            "current": {**snap["current"], "bytes": snap["current"]["value"], "kind": "instantaneous", "note": CURRENT_NOTE},
            "lifetime_peak": {
                **snap["peak"], "bytes": snap["peak"]["value"],
                "kind": "cgroup_lifetime_peak", "per_request": False, "note": LIFETIME_PEAK_NOTE,
            },
            "limit": {**snap["max"], "bytes": snap["max"]["value"] if isinstance(snap["max"]["value"], int) else None,
                      "unlimited": snap["max"]["value"] == "max"},
            "events": snap["events"],
            "sampled": run["sampled"] if run else {"status": "not_applicable", "note": SAMPLED_NOTE},
            "counters_reset": False,
        }
        for key in ("current", "lifetime_peak", "limit"):
            out[key].pop("value", None)
        out["a8"] = _evaluate_a8(server, child, snap)
        return out
    except Exception:  # noqa: BLE001 - evidence only, never fail the probe
        return _unavailable("error", "unexpected error while collecting cgroup evidence")
