"""Test_Runner: bounded, isolated, repeatable pytest Executions (Requirements 8.1 to 8.10, 11.9).

Isolation is for repeatability and bounded resource use. It is not a security sandbox
(Requirement 14.6): tests are reviewed bundled Fixtures, not untrusted code.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ghostproof.engine import config
from ghostproof.engine.classify import RunOutput
from ghostproof.engine.digests import file_digest, production_code_digest

SRC_DIR = str(Path(__file__).resolve().parent.parent.parent)

TRUSTED_INI = (
    "[pytest]\n"
    "markers =\n"
    "    req(id): GhostProof requirement marker\n"
    "xfail_strict = false\n"
    "console_output_style = classic\n"
)
TRUSTED_INI_SHA256 = hashlib.sha256(TRUSTED_INI.encode("utf-8")).hexdigest()

# argv with placeholders, recorded in the Comparable_Inputs (8.10)
ARGV_TEMPLATE: tuple[str, ...] = (
    "<PYTHON>", "-X", "utf8", "-m", "pytest",
    "-c", "<DISPOSABLE>/control/pytest.ini", "--rootdir", "<DISPOSABLE>/work",
    "--noconftest", "--strict-markers", "-p", "no:cacheprovider", "-p", "ghostproof.engine.plugin",
    "--ghostproof-report", "<DISPOSABLE>/control/records.jsonl",
    "-q", "--no-header", "-o", "addopts=", "<DISPOSABLE>/work/<TARGETS>",
)

ENV_TEMPLATE: dict[str, str] = {
    "PATH": "/usr/bin:/bin",
    "PYTHONPATH": "<DISPOSABLE>/work:<GHOSTPROOF_SRC>",
    "PYTHONHASHSEED": "0",
    "PYTHONDONTWRITEBYTECODE": "1",
    "PYTHONNOUSERSITE": "1",
    "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
    "LC_ALL": "C.UTF-8",
    "LANG": "C.UTF-8",
    "HOME": "<DISPOSABLE>/control",
    "TMPDIR": "<DISPOSABLE>/control/tmp",
}


# Child processes that could not be reaped after SIGKILL (termination_failed). The Backend keeps its
# Run slot held until poll_unreaped() returns 0.
_UNREAPED: list[subprocess.Popen] = []
_UNREAPED_LOCK = threading.Lock()


def poll_unreaped() -> int:
    """Number of children that still have not exited. Reaps the ones that have."""
    with _UNREAPED_LOCK:
        _UNREAPED[:] = [p for p in _UNREAPED if p.poll() is None]
        return len(_UNREAPED)


# Optional observer called with the child's pid right after launch (the Backend uses it to verify that the child is in
# the measured cgroup). It must not raise or block; exceptions are ignored.
on_spawn: "Callable[[int], None] | None" = None


class UnsupportedPlatform(RuntimeError):
    error_code = "unsupported_platform"


def ensure_supported_platform() -> None:
    if not (sys.platform.startswith("linux") or sys.platform == "darwin"):
        raise UnsupportedPlatform(f"unsupported platform {sys.platform!r}: only Linux and macOS are supported")


@dataclass(frozen=True)
class RunnerConfig:
    execution_timeout_s: float = float(config.EXECUTION_TIMEOUT_S)
    sigterm_grace_s: float = config.SIGTERM_GRACE_S
    reap_wait_s: float = config.REAP_WAIT_S
    output_cap_bytes: int = config.OUTPUT_CAP_BYTES
    record_cap_bytes: int = config.RECORD_CAP_BYTES
    diagnostic_cap_bytes: int = config.DIAGNOSTIC_CAP_BYTES
    cleanup_retry_delay_s: float = config.CLEANUP_RETRY_DELAY_S
    python: str = sys.executable


@dataclass
class ExecutionRecord:
    run: RunOutput
    diagnostics: dict[str, Any] = field(default_factory=dict)
    cleanup_failures: list[dict] = field(default_factory=list)
    termination_failed: bool = False


class _Capture(threading.Thread):
    """Keeps the first ``cap`` bytes of a pipe, counts and discards the rest."""

    def __init__(self, stream: Any, cap: int) -> None:
        super().__init__(daemon=True)
        self._stream, self._cap = stream, cap
        self.data = bytearray()
        self.total = 0

    def run(self) -> None:
        try:
            while True:
                chunk = self._stream.read(4096)
                if not chunk:
                    break
                self.total += len(chunk)
                room = self._cap - len(self.data)
                if room > 0:
                    self.data.extend(chunk[:room])
        except (OSError, ValueError):
            pass


def _pgroup_alive(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _kill_group(proc: subprocess.Popen, cfg: RunnerConfig) -> bool:
    """SIGTERM the group, wait, SIGKILL, wait. Returns False when the child was not reaped."""
    pgid = proc.pid
    try:
        os.killpg(pgid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        proc.wait(timeout=cfg.sigterm_grace_s)
        return True
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(pgid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    try:
        proc.wait(timeout=cfg.reap_wait_s)
        return True
    except subprocess.TimeoutExpired:
        return False


def _normalize(text: str, root: str, python: str) -> str:
    return text.replace(root, "<DISPOSABLE>").replace(python, "<PYTHON>").replace(SRC_DIR, "<GHOSTPROOF_SRC>")


def _remove_tree(path: str, cfg: RunnerConfig, failures: list[dict]) -> None:
    try:
        shutil.rmtree(path)
        return
    except OSError:
        time.sleep(cfg.cleanup_retry_delay_s)
    try:
        shutil.rmtree(path)
    except OSError as exc:
        failures.append({"error_code": "cleanup_failed", "path": "<DISPOSABLE>", "exception_type": type(exc).__name__})
        shutil.rmtree(path, ignore_errors=True)


def _read_records(path: Path, cap: int) -> tuple[tuple[dict, ...] | None, bool]:
    """(records or None, over_limit)."""
    try:
        size = path.stat().st_size
    except OSError:
        return None, False
    if size > cap:
        return None, True
    try:
        out = []
        for line in path.read_bytes().decode("utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                if not isinstance(rec, dict):
                    return None, False
                out.append(rec)
        return tuple(out), False
    except (OSError, ValueError):
        return None, False


def execute(
    work_files: Mapping[str, bytes],
    targets: list[str],
    *,
    production_paths: tuple[str, ...] = (),
    expected_production_digest: str | None = None,
    deadline_at: float | None = None,
    cfg: RunnerConfig | None = None,
    collect_only: bool = False,
) -> ExecutionRecord:
    """Run one pytest subprocess in a fresh Disposable_Copy and return the structured result.

    ``work_files`` maps relative paths to the exact bytes written into ``work/``. When
    ``expected_production_digest`` is given, the copied Production_Code is verified against it before
    launch (8.5) and a mismatch yields ``digest_mismatch`` without launching (8.6)."""
    cfg = cfg or RunnerConfig()
    ensure_supported_platform()
    budget_limited = False
    timeout = cfg.execution_timeout_s
    if deadline_at is not None:
        remaining = deadline_at - time.monotonic()
        if remaining <= 0:
            return ExecutionRecord(RunOutput("run_budget"))
        if remaining < timeout:
            timeout, budget_limited = remaining, True

    failures: list[dict] = []
    try:
        root = tempfile.mkdtemp(prefix="gp-")
    except OSError:
        return ExecutionRecord(RunOutput("copy_failed"))
    proc: subprocess.Popen | None = None
    readers: list[_Capture] = []
    try:
        work, control = Path(root) / "work", Path(root) / "control"
        try:
            (control / "tmp").mkdir(parents=True)
            work.mkdir()
            for rel, data in work_files.items():
                dest = work / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
            (control / "pytest.ini").write_text(TRUSTED_INI, encoding="utf-8")
        except OSError:
            return ExecutionRecord(RunOutput("copy_failed"), cleanup_failures=failures)

        if expected_production_digest is not None:
            try:
                got = production_code_digest({p: file_digest((work / p).read_bytes()) for p in production_paths})
            except OSError:
                got = None
            if got != expected_production_digest:
                return ExecutionRecord(RunOutput("digest_mismatch"), cleanup_failures=failures)

        records_path = control / "records.jsonl"
        argv = [cfg.python, "-X", "utf8", "-m", "pytest", "-c", str(control / "pytest.ini"),
                "--rootdir", str(work), "--noconftest", "--strict-markers", "-p", "no:cacheprovider",
                "-p", "ghostproof.engine.plugin", "--ghostproof-report", str(records_path),
                "-q", "--no-header", "-o", "addopts="]
        # Targets are passed as absolute paths below the Disposable_Copy. With a trusted ini outside the
        # rootdir, pytest builds node ids without the file part for relative arguments (verified with
        # pytest 9.2), so relative targets would give ambiguous ids.
        abs_targets = [str(work / head) + sep + tail for head, sep, tail in (t.partition("::") for t in targets)]
        argv += (["--collect-only"] + sorted(abs_targets)) if collect_only else abs_targets
        env = {k: v.replace("<DISPOSABLE>", root).replace("<GHOSTPROOF_SRC>", SRC_DIR)
               for k, v in ENV_TEMPLATE.items()}
        env["PYTHONPATH"] = f"{work}{os.pathsep}{SRC_DIR}"
        env["HOME"], env["TMPDIR"] = str(control), str(control / "tmp")

        try:
            proc = subprocess.Popen(argv, cwd=str(work), env=env, shell=False, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        except OSError:
            return ExecutionRecord(RunOutput("launch_failed"), cleanup_failures=failures)
        readers = [_Capture(proc.stdout, cfg.output_cap_bytes), _Capture(proc.stderr, cfg.output_cap_bytes)]
        for r in readers:
            r.start()
        if on_spawn is not None:
            try:
                on_spawn(proc.pid)
            except Exception:  # noqa: BLE001 - observation only
                pass

        killed = False
        reaped = True
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            killed = True
            reaped = _kill_group(proc, cfg)
        if _pgroup_alive(proc.pid):  # stragglers that outlive the direct child
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            time.sleep(0.1)
        for r in readers:
            r.join(timeout=2)

        diagnostics = {
            "stdout": _normalize(readers[0].data.decode("utf-8", "replace")[-cfg.diagnostic_cap_bytes:], root, cfg.python),
            "stderr": _normalize(readers[1].data.decode("utf-8", "replace")[-cfg.diagnostic_cap_bytes:], root, cfg.python),
            "stdout_total_bytes": readers[0].total, "stderr_total_bytes": readers[1].total,
        }
        if killed:
            status = "run_budget" if budget_limited else "timeout"
            return ExecutionRecord(RunOutput(status), diagnostics, failures, termination_failed=not reaped)
        rc = proc.returncode
        if rc is not None and rc < 0:
            return ExecutionRecord(RunOutput("signal", None, -rc), diagnostics, failures)
        records, over = _read_records(records_path, cfg.record_cap_bytes)
        if over:
            return ExecutionRecord(RunOutput("output_limit", rc), diagnostics, failures)
        return ExecutionRecord(RunOutput("exited", rc, None, records), diagnostics, failures)
    finally:
        if proc is not None and proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                proc.wait(timeout=cfg.reap_wait_s)
            except subprocess.TimeoutExpired:
                pass
        if proc is not None and proc.poll() is None:
            with _UNREAPED_LOCK:
                _UNREAPED.append(proc)
        if proc is not None:
            for stream, reader in ((proc.stdout, readers[0] if readers else None), (proc.stderr, readers[1] if len(readers) > 1 else None)):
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
        _remove_tree(root, cfg, failures)
