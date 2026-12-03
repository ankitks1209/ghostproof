"""Run the Gate A probe locally and record real responses (LOCAL, not hosted).

Usage: .venv/bin/python scripts/gate_a_local.py
Writes docs/feasibility/gate-a-local.json.
"""

from __future__ import annotations

import glob
import json
import os
import platform
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "feasibility" / "gate-a-local.json"
ORIGIN = "http://localhost:5173"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def temp_dirs() -> list[str]:
    return sorted(glob.glob(os.path.join(tempfile.gettempdir(), "gp-probe-*")))


def main() -> int:
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    env = dict(os.environ, PORT=str(port), GHOSTPROOF_ALLOWED_ORIGINS=ORIGIN)
    before = temp_dirs()
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "probe.app:app", "--host", "127.0.0.1",
         "--port", str(port), "--workers", "1", "--log-level", "warning"],
        cwd=str(ROOT), env=env, start_new_session=True,
    )
    record: dict = {}
    try:
        with httpx.Client(base_url=base, timeout=60) as c:
            for _ in range(100):
                try:
                    if c.get("/health").status_code == 200:
                        break
                except httpx.HTTPError:
                    time.sleep(0.1)
            record["health"] = c.get("/health").json()
            record["info"] = c.get("/probe/info").json()
            record["pass"] = c.post("/probe/pass?cmd=ignored").json()
            record["fail"] = c.post("/probe/fail").json()
            record["timeout"] = c.post("/probe/timeout").json()

            # Concurrency: a second request while the timeout probe runs -> 409.
            holder: dict = {}
            t = threading.Thread(
                target=lambda: holder.update(r=httpx.post(f"{base}/probe/timeout", timeout=60))
            )
            t.start()
            time.sleep(1.0)
            r = c.post("/probe/pass")
            record["concurrent_request_during_run"] = {"status_code": r.status_code, "body": r.json()}
            t.join()
            record["concurrent_first_request_status"] = holder["r"].status_code
            record["after_concurrency_health"] = c.get("/health").json()

            # CORS.
            ok = c.get("/health", headers={"Origin": ORIGIN})
            bad = c.get("/health", headers={"Origin": "http://evil.example"})
            pre = c.options("/probe/pass", headers={
                "Origin": ORIGIN, "Access-Control-Request-Method": "POST"})
            record["cors"] = {
                "configured_origin": ORIGIN,
                "allowed_origin_header": ok.headers.get("access-control-allow-origin"),
                "disallowed_origin_header": bad.headers.get("access-control-allow-origin"),
                "preflight_status": pre.status_code,
                "preflight_allow_methods": pre.headers.get("access-control-allow-methods"),
            }
    finally:
        server.send_signal(signal.SIGTERM)
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(server.pid, signal.SIGKILL)
            server.wait()

    time.sleep(0.3)
    after = temp_dirs()
    leftover = subprocess.run(["/bin/ps", "-axo", "pid,command"], capture_output=True, text=True).stdout
    leftover_lines = [ln for ln in leftover.splitlines()
                      if ("probe.app:app" in ln or "test_probe_" in ln) and "gate_a_local" not in ln]
    doc = {
        "label": "LOCAL run on the developer machine. NOT a hosted result.",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "sys_platform": sys.platform,
        "server_bind": f"127.0.0.1:{port}",
        "responses": record,
        "cleanup_verification": {
            "gp_probe_temp_dirs_before": before,
            "gp_probe_temp_dirs_after": after,
            "leftover_probe_processes": leftover_lines,
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, indent=2) + "\n")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
