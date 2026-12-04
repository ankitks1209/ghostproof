"""Gate B measurement script (Requirements 19.4 to 19.7). Standard library plus the project's own engine only.

    .venv/bin/python scripts/gate_b.py --base-url https://<service>.onrender.com --out-dir gate-b-run

Uses only the six approved API operations. It records measurements. It never decides: PASS or FAIL for Gate B is a
human decision (docs/feasibility/gate-b.md). Results from a local Backend are labelled `local dry run` and are not
hosted evidence.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ghostproof.engine import config, report as report_mod  # noqa: E402

DURATION_TARGET_S = 60          # design target (Requirement 19.7)
MEMORY_LIMIT_BYTES = 450_000_000  # provisional limit (decimal MB, as approved for Gate A row A8)
POLL_S = 2.0
RUN_TIMEOUT_S = 600


def http(method: str, url: str, body: bytes | None = None, timeout: float = 120) -> tuple[int, bytes, float]:
    req = urllib.request.Request(url, data=body, method=method, headers={"Content-Type": "application/json"} if body else {})
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(), time.perf_counter() - t0
    except urllib.error.HTTPError as e:
        return e.code, e.read(), time.perf_counter() - t0


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--fixture", default="payment_retry")
    args = ap.parse_args()
    base = args.base_url.rstrip("/")
    host = urlparse(base).hostname or ""
    local = host in ("localhost", "127.0.0.1", "::1")
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    res: dict = {
        "evidence_class": "local dry run (not hosted evidence)" if local else "hosted measurement (automated, one deployment, not a benchmark)",
        "base_url": base, "started_at": now(), "client": "scripts/gate_b.py", "decision": "none: a human decides Gate B",
        "items": {},
    }
    items = res["items"]

    # 1. health, release compatibility
    status, body, latency = http("GET", f"{base}/api/v1/health", timeout=150)
    res["first_request_latency_s"] = round(latency, 3)
    res["first_request_note"] = "observed first-request latency of this script, not a hibernation test"
    health = json.loads(body) if status == 200 else {}
    items["health"] = {"status": status, "body": health}
    if status != 200:
        res["error"] = f"health returned {status}"
        (out / "gate-b-results.json").write_text(json.dumps(res, indent=2) + "\n")
        print(json.dumps(res, indent=2))
        return 1

    # 2. fixtures (read-only)
    status, body, _ = http("GET", f"{base}/api/v1/fixtures")
    items["fixtures"] = {"status": status, "ids": [f["fixture_id"] for f in json.loads(body)] if status == 200 else None}

    # 3. start the reference Run, then a concurrent POST that must be rejected
    payload = json.dumps({"fixture_id": args.fixture}).encode()
    t_start = time.perf_counter()
    status, body, accept_latency = http("POST", f"{base}/api/v1/runs", payload)
    started = json.loads(body) if status == 202 else {}
    items["run_start"] = {"status": status, "body": started, "response_time_s": round(accept_latency, 3), "requirement": "202 within 2 s (provisional)"}
    if status != 202:
        res["error"] = f"run start returned {status}"
        (out / "gate-b-results.json").write_text(json.dumps(res, indent=2) + "\n")
        print(json.dumps(res, indent=2))
        return 1
    run_id = started["run_id"]
    s2, b2, _ = http("POST", f"{base}/api/v1/runs", payload)
    body2 = json.loads(b2) if b2 else {}
    items["concurrent_post"] = {"status": s2, "body": body2, "expected": "409 busy with the active run id",
                                "matches": s2 == 409 and body2.get("error_code") == "busy" and body2.get("active_run_id") == run_id}

    # 4. poll to completion and record the client-observed duration
    polls = 0
    last: dict = {}
    while time.perf_counter() - t_start < RUN_TIMEOUT_S:
        st, b, _ = http("GET", f"{base}/api/v1/runs/{run_id}")
        polls += 1
        last = json.loads(b) if st == 200 else {"status": f"http {st}"}
        if last.get("status") in ("completed", "failed"):
            break
        time.sleep(POLL_S)
    duration = time.perf_counter() - t_start
    items["run"] = {"final_status": last, "client_observed_duration_s": round(duration, 2), "polls": polls, "poll_interval_s": POLL_S,
                    "note": "wall time between the start request and the first terminal status seen by this script, to within one poll interval",
                    "design_target_s": DURATION_TARGET_S, "within_target": duration <= DURATION_TARGET_S}

    # 5. download the Report: size, schema compatibility, validation
    st, rb, _ = http("GET", f"{base}/api/v1/runs/{run_id}/report")
    items["report"] = {"status": st, "size_bytes": len(rb) if st == 200 else None}
    hosted = None
    if st == 200:
        (out / "hosted-report.json").write_bytes(rb)
        try:
            hosted = report_mod.parse_report(rb)
            payload_ = hosted["evidence_payload"]
            items["report"].update({
                "parsed_and_valid": True, "evidence_hash": hosted["evidence_hash"], "evidence_source": hosted["run_metadata"]["evidence_source"],
                "schema_version": payload_["schema_version"], "engine_version": payload_["comparable_inputs"]["engine_version"],
                "revision": hosted["run_metadata"]["provenance"]["evaluated_source_revision"]})
            items["release_compatibility"] = {
                "backend_version": health.get("version"), "report_engine_version": payload_["comparable_inputs"]["engine_version"],
                "report_schema_major": int(payload_["schema_version"].split(".")[0]), "frontend_supported_schema_major": report_mod.SUPPORTED_SCHEMA_MAJOR,
                "compatible": health.get("version") == payload_["comparable_inputs"]["engine_version"] and int(payload_["schema_version"].split(".")[0]) == report_mod.SUPPORTED_SCHEMA_MAJOR}
        except report_mod.ReportError as exc:
            items["report"].update({"parsed_and_valid": False, "error": str(exc)})

    # 6. hosted versus local CLI Evidence_Payload (the same comparison command the CI uses)
    local_report = out / "local-cli-report.json"
    r = subprocess.run([sys.executable, "-m", "ghostproof.cli", "run", args.fixture, "--out", str(local_report), "--environment-label", "local"],
                       cwd=ROOT, capture_output=True, text=True)
    if r.returncode == 0 and hosted is not None:
        verdict, paths = report_mod.compare_reports(hosted, report_mod.parse_report(local_report.read_bytes()))
        items["hosted_vs_cli"] = {"verdict": verdict, "differing_paths": paths[:20], "expected": "identical"}
        recorded = ROOT / "evidence" / "recorded" / f"{args.fixture}.json"
        if recorded.exists():
            v2, p2 = report_mod.compare_reports(hosted, report_mod.parse_report(recorded.read_bytes()))
            items["hosted_vs_recorded_report"] = {"verdict": v2, "differing_paths": p2[:20]}
    else:
        items["hosted_vs_cli"] = {"verdict": "not measured", "reason": "local CLI run failed or no valid hosted report", "stderr": r.stderr[-300:]}

    # 7. aggregate peak memory from the Backend's cgroup evidence (Requirement 19.5)
    mem = hosted["run_metadata"]["diagnostics"].get("cgroup_memory") if hosted else None
    if mem is None:
        items["aggregate_peak_memory"] = {"result": "not measured", "reason": "the Report has no cgroup_memory diagnostics"}
    else:
        peak = (mem.get("lifetime_peak") or {}).get("bytes")
        a8 = mem.get("a8") or {}
        items["aggregate_peak_memory"] = {
            "source": "cgroup v2 memory.peak, lifetime of the Backend's cgroup (a conservative upper bound, not per request, never reset)",
            "status": mem.get("status"), "lifetime_peak_bytes": peak, "limit_bytes": MEMORY_LIMIT_BYTES,
            "below_limit": (peak is not None and peak < MEMORY_LIMIT_BYTES) if mem.get("status") == "ok" else None,
            "evidence_sufficient": a8.get("evidence_sufficient"), "reasons_insufficient": a8.get("reasons_insufficient"),
            "memory_max_bytes": (mem.get("limit") or {}).get("bytes"), "events": (mem.get("events") or {}).get("value"),
            "server_contained": (mem.get("server_containment") or {}).get("contained"), "child_contained": (mem.get("child_containment") or {}).get("contained"),
        }

    # 8. retained report discard is covered by tests; cold start and hibernation recovery are manual steps
    items["cold_start_and_recovery"] = {"result": "not measured by this script", "see": "docs/feasibility/gate-b.md steps 7 and 8"}
    res["finished_at"] = now()
    (out / "gate-b-results.json").write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
