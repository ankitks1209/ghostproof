# Gate B evidence, first idle-window cycle (2026-12-04, about 19:58 to 20:03 UTC)

Evidence class: hosted measurement of one deployment on one day, taken by the project owner from their own machine against the production Backend (`https://ghostproof-backend-rhmi.onrender.com`, revision `36a5c8baf842f65480332184b6d5408a7686d1fd`). Files are unmodified copies. This folder is separate from `../gate-b-hosted-evidence/` (the earlier run of 15:11 UTC), which is untouched. Nothing here marks Gate B passed.

| File | What it is |
|---|---|
| `first-request-latency.txt` | One `curl` of `/api/v1/health` the owner ran after an attempted idle period: HTTP 200, total 1.102882 s. The file has no timestamps (its modification time was 19:58 UTC) and does not contain the connect and start-transfer times. Treat it as an **observed first-request latency**. It is not a confirmed cold start (see below). |
| `recovery/gate-b-results.json` | Output of `scripts/gate_b.py` started 19:59:02 UTC, about one minute after the request above: 202 in 0.411 s, concurrent POST 409 `busy` with the matching run id, 22 of 22 executions, client-observed 66.93 s, report 34,240 bytes, hosted versus CLI and versus the recorded report `identical`, compatible. First-request latency of that script: 0.469 s. |
| `recovery/hosted-report.json` | The Report that run downloaded. `run_metadata.started_at` 19:59:03Z, `finished_at` 20:00:08Z (65 s between recorded timestamps, 1 s resolution). |
| `recovery/local-cli-report.json` | A local macOS CLI Report used by the script for the comparison. Not hosted. |
| `browser/ghostproof-report-403e12df-1404-4f53-98ae-bcf36aa0c4ee.json` | The Report downloaded with **Download JSON** after a live run started in Chrome from `https://ghostproof.pages.dev` and opened with **Open in workspace**. `evidence_source` live, started 20:02:05Z, finished 20:03:11Z (66 s between recorded timestamps). |
| `SHA256SUMS` | Checksums of the files above (an integrity check of this copy, not proof of authenticity). |

## Checks the agent performed locally (no hosted request)

- Both Reports parse with the engine's strict parser, and the SHA-256 recomputed from each `evidence_payload` equals the stored `evidence_hash`: `31c51b18b3f4172d98e1a1aed332df079a9b56c4276609a756e42c5077cd1ecb`.
- `ghostproof compare` prints `identical` for: recorded versus browser Report, recorded versus recovery Report, recorded versus local CLI Report, recovery versus browser Report, and the 15:11 UTC Report versus the browser Report. The two hosted Reports differ in bytes only in `run_metadata` (run ids and timestamps), which is not hashed.
- Both Reports: `evidence_source` live, `environment_label` hosted, `run_status` completed, no failure, `cleanup_failures` empty, Backend revision `36a5c8baf842...`, OS Linux 7.0.0-1009-aws, Python 3.12.16.
- Memory (cgroup v2, `run_metadata.diagnostics.cgroup_memory`), identical in both: lifetime peak 106,057,728 bytes (kind `cgroup_lifetime_peak`, not per request, counters not reset) against 450,000,000; `a8.evidence_sufficient` true with no reasons; server and child containment true; all event counters 0 including `oom_kill`; `memory.max` 536,870,912; sampled memory not measured. Current memory after the run: 78,438,400 bytes (browser) and 77,549,568 bytes (recovery).
- Sanitization scan for home-directory paths, e-mail addresses, IP addresses and token words found nothing.

## What these files do and do not show

- **Not a confirmed cold start.** No evidence shows the service was asleep at about 19:58 UTC. The agent's last request was before 19:36 UTC. What other requests were made before 19:58 UTC is not recorded, and the 1.10 s latency is what a running service gives. Keep it as "observed first-request latency after attempted inactivity".
- **Restart between runs is indicated, not timed.** The cgroup lifetime peak was 111,538,176 bytes at 15:12 UTC and is 106,057,728 bytes at 19:59 UTC. `memory.peak` does not decrease inside one cgroup, so the cgroup was recreated at some time between those two runs. When, and for how long the service was idle, is not known. The same truncated `cgroup_id` is not evidence of the same container, because it hashes a path that stays the same.
- **Recovery after hibernation is therefore not established.** The recovery run itself completed 22 of 22 and compared `identical`.
- **Duration.** Client-observed 66.93 s, and 65 s and 66 s between recorded timestamps, against the 60 s design target. The earlier run at 15:11 UTC took 61.41 s client-observed. All three are target deviations with every mandatory limit met. The owner's acceptance on record names the 61.41 s run.
- **Browser run details not provided:** the "N of 22 executions finished" counts shown, the Chrome version and the console output were not supplied, so they are not recorded.
