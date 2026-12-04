"""Gate A hosted probe backend (task 1.2).

Proves that the host can run bounded pytest subprocesses. It runs FIXED,
bundled micro-fixtures only. No endpoint accepts input that selects code,
commands, paths, or parameters; query strings and bodies are ignored.

Start (single worker; the busy slot is process-local):
    uvicorn probe.app:app --host 0.0.0.0 --port $PORT

Environment:
    GHOSTPROOF_ALLOWED_ORIGINS  comma-separated CORS origins (default: none).
"""

from __future__ import annotations

import os
import platform
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from probe import cgroup_memory

# --- Fixed probe constants (never request-controlled) -----------------------
PROBE_TIMEOUT_S = 5.0
SLEEP_TEST_S = 60
SIGTERM_GRACE_S = 2.0
REAP_WAIT_S = 5.0
OUTPUT_CAP_BYTES = 8 * 1024  # per stream; remainder is discarded
CLEANUP_RETRY_DELAY_S = 0.5

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"
FIXTURES = {
    "pass": "test_probe_pass.py",
    "fail": "test_probe_fail.py",
    "timeout": "test_probe_sleep.py",
}
EXPECTED_OUTCOME = {"pass": "pass", "fail": "fail", "timeout": "timeout"}

PROBE_CONSTANTS: dict[str, Any] = {
    "probe_timeout_s": PROBE_TIMEOUT_S,
    "sleep_test_s": SLEEP_TEST_S,
    "sigterm_grace_s": SIGTERM_GRACE_S,
    "reap_wait_s": REAP_WAIT_S,
    "output_cap_bytes_per_stream": OUTPUT_CAP_BYTES,
    "max_concurrent_executions": 1,
    "queue": False,
}

# --- Admission: one active execution, no queue -------------------------------
_slot = threading.Lock()


def _allowed_origins() -> list[str]:
    raw = os.environ.get("GHOSTPROOF_ALLOWED_ORIGINS", "")
    return [o.strip() for o in raw.split(",") if o.strip() and o.strip() != "*"]


app = FastAPI(title="GhostProof Gate A probe", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins(),
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=[],
    allow_credentials=False,
)


# --- Memory evidence ---------------------------------------------------------
def _maxrss_bytes(value: int) -> int:
    # ru_maxrss: bytes on macOS, KiB on Linux.
    return value if sys.platform == "darwin" else value * 1024


def _own_rss_bytes() -> tuple[int | None, str]:
    """Current RSS of this process, without third-party libraries."""
    try:
        if sys.platform.startswith("linux"):
            with open("/proc/self/status", encoding="ascii") as fh:
                for line in fh:
                    if line.startswith("VmRSS:"):
                        return int(line.split()[1]) * 1024, "/proc/self/status VmRSS"
        else:
            out = subprocess.run(
                ["/bin/ps", "-o", "rss=", "-p", str(os.getpid())],
                capture_output=True, text=True, timeout=2, check=True,
                env={"PATH": "/usr/bin:/bin"},
            ).stdout.strip()
            return int(out) * 1024, "ps -o rss= (KiB converted to bytes)"
    except Exception:  # noqa: BLE001 - evidence only, never fail the probe
        pass
    return None, "unavailable"


def _memory_evidence(cgroup_run: dict[str, Any] | None = None) -> dict[str, Any]:
    own_rss, own_src = _own_rss_bytes()
    self_peak = _maxrss_bytes(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    child_max = _maxrss_bytes(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    return {
        "own_process_rss_bytes": own_rss,
        "own_process_rss_source": own_src,
        "own_process_peak_rss_bytes": self_peak,
        "own_process_peak_rss_note": "RUSAGE_SELF ru_maxrss: lifetime peak of this server process.",
        "child_maxrss_cumulative_bytes": child_max,
        "child_maxrss_note": (
            "RUSAGE_CHILDREN ru_maxrss: cumulative maximum RSS over all reaped "
            "descendants of this server process since it started. It is NOT "
            "per-call and NOT an aggregate (summed or simultaneous) peak."
        ),
        "aggregate_peak_memory_measured": False,
        "aggregate_peak_memory_note": (
            "Aggregate peak memory (server plus subprocesses) is not measured here; "
            "read it from the host dashboard/metrics."
        ),
        "cgroup": cgroup_memory.cgroup_evidence(cgroup_run),
    }


# --- Subprocess execution ----------------------------------------------------
class _Capture(threading.Thread):
    """Keeps the first OUTPUT_CAP_BYTES of a pipe, counts and discards the rest."""

    def __init__(self, stream: Any) -> None:
        super().__init__(daemon=True)
        self._stream = stream
        self.data = bytearray()
        self.total = 0

    def run(self) -> None:
        try:
            while True:
                chunk = self._stream.read(4096)
                if not chunk:
                    break
                self.total += len(chunk)
                room = OUTPUT_CAP_BYTES - len(self.data)
                if room > 0:
                    self.data.extend(chunk[:room])
        except (OSError, ValueError):
            pass

    def result(self) -> dict[str, Any]:
        return {
            "text": self.data.decode("utf-8", errors="replace"),
            "total_bytes": self.total,
            "truncated": self.total > OUTPUT_CAP_BYTES,
        }


def _pgroup_alive(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _terminate_group(proc: subprocess.Popen[bytes], pgid: int) -> tuple[int | None, str]:
    """SIGTERM the process group, escalate to SIGKILL after the grace period."""
    try:
        os.killpg(pgid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        return proc.wait(timeout=SIGTERM_GRACE_S), "sigterm"
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(pgid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    try:
        return proc.wait(timeout=REAP_WAIT_S), "sigkill"
    except subprocess.TimeoutExpired:
        return None, "termination_failed"


def _remove_tree(path: str) -> None:
    try:
        shutil.rmtree(path)
    except OSError:
        time.sleep(CLEANUP_RETRY_DELAY_S)
        shutil.rmtree(path, ignore_errors=True)


def _start_sampler(pid: int) -> "cgroup_memory.RunSampler | None":
    """Observation-only cgroup sampler for the child. Never affects the probe."""
    try:
        if not sys.platform.startswith("linux"):
            return None
        sampler = cgroup_memory.RunSampler(cgroup_memory.CgroupV2.locate(), pid)
        sampler.start()
        return sampler
    except Exception:  # noqa: BLE001 - evidence only, never fail the probe
        return None


def _run_probe(kind: str) -> dict[str, Any]:
    tmp = tempfile.mkdtemp(prefix="gp-probe-")
    started = time.monotonic()
    proc: subprocess.Popen[bytes] | None = None
    out_t: _Capture | None = None
    err_t: _Capture | None = None
    sampler: cgroup_memory.RunSampler | None = None
    result: dict[str, Any] = {}
    try:
        work = Path(tmp) / "work"
        control = Path(tmp) / "control"
        (control / "tmp").mkdir(parents=True)
        work.mkdir()
        shutil.copyfile(FIXTURE_DIR / FIXTURES[kind], work / FIXTURES[kind])

        env = {
            "PATH": "/usr/bin:/bin",
            "PYTHONPATH": str(work),
            "PYTHONHASHSEED": "0",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONNOUSERSITE": "1",
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
            "LC_ALL": "C.UTF-8",
            "LANG": "C.UTF-8",
            "HOME": str(control),
            "TMPDIR": str(control / "tmp"),
        }
        argv = [
            sys.executable, "-m", "pytest",
            "-p", "no:cacheprovider",
            "--noconftest",
            "-o", "addopts=",
            f"--rootdir={work}",
            "-q",
            FIXTURES[kind],
        ]
        proc = subprocess.Popen(
            argv, cwd=str(work), env=env, shell=False,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            start_new_session=True,
        )
        pgid = proc.pid  # new session => pgid == pid
        out_t, err_t = _Capture(proc.stdout), _Capture(proc.stderr)
        out_t.start()
        err_t.start()
        sampler = _start_sampler(proc.pid)

        timed_out = False
        termination = "not_needed"
        try:
            exit_code = proc.wait(timeout=PROBE_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            timed_out = True
            exit_code, termination = _terminate_group(proc, pgid)
        # Group kill also covers any stragglers that outlive the direct child.
        if _pgroup_alive(pgid):
            try:
                os.killpg(pgid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            time.sleep(0.2)
        group_gone = not _pgroup_alive(pgid)
        out_t.join(timeout=2)
        err_t.join(timeout=2)

        if timed_out:
            outcome = "timeout"
        elif exit_code == 0:
            outcome = "pass"
        elif exit_code == 1:
            outcome = "fail"
        else:
            outcome = "error"
        result = {
            "probe": kind,
            "expected_outcome": EXPECTED_OUTCOME[kind],
            "outcome": outcome,
            "as_expected": outcome == EXPECTED_OUTCOME[kind],
            "exit_code": exit_code,
            "timed_out": timed_out,
            "termination": termination,
            "child_reaped": proc.returncode is not None,
            "process_group_gone": group_gone,
            "stdout": out_t.result(),
            "stderr": err_t.result(),
            "argv_template": [
                a.replace(sys.executable, "<PYTHON>").replace(str(work), "<DISPOSABLE>/work")
                for a in argv
            ],
            "env_names": sorted(env),
        }
        return result
    finally:
        # Never leave a running child behind (also on unexpected errors).
        if proc is not None and proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                proc.wait(timeout=REAP_WAIT_S)
            except subprocess.TimeoutExpired:
                pass
        # Close the parent's pipe ends once the child is reaped and readers are done.
        # A pipe whose reader thread is still alive is left open (closing it would
        # block on the buffered-reader lock); the daemon reader ends at EOF.
        if proc is not None:
            for stream, reader in ((proc.stdout, out_t), (proc.stderr, err_t)):
                if stream is None:
                    continue
                if reader is not None and reader.is_alive():
                    reader.join(timeout=1)
                    if reader.is_alive():
                        continue
                try:
                    stream.close()
                except OSError:
                    pass
        if sampler is not None:
            result["_cgroup_run"] = sampler.stop()
        _remove_tree(tmp)
        removed = not os.path.exists(tmp)
        elapsed = round(time.monotonic() - started, 3)
        result["elapsed_s"] = elapsed
        result["temp_dir_removed"] = removed


def _execute(kind: str) -> dict[str, Any]:
    # Atomic admission: non-blocking acquire, no queue.
    if not _slot.acquire(blocking=False):
        raise HTTPException(status_code=409, detail={"error": "busy"})
    try:
        result = _run_probe(kind)
        # Memory evidence is taken after the child has been reaped.
        result["memory"] = _memory_evidence(result.pop("_cgroup_run", None))
        result["python_version"] = platform.python_version()
        result["constants"] = PROBE_CONSTANTS
        return result
    finally:
        # Released only after the subprocess has been reaped (see _run_probe).
        _slot.release()


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "busy": _slot.locked()}


@app.get("/probe/info")
def info() -> dict[str, Any]:
    return {
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "sys_platform": sys.platform,
        "constants": PROBE_CONSTANTS,
        "probes": sorted(FIXTURES),
        "memory": _memory_evidence(),
        "cors_allowed_origins": _allowed_origins(),
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/probe/pass")
def probe_pass() -> dict[str, Any]:
    return _execute("pass")


@app.post("/probe/fail")
def probe_fail() -> dict[str, Any]:
    return _execute("fail")


@app.post("/probe/timeout")
def probe_timeout() -> dict[str, Any]:
    return _execute("timeout")
