# Gate A results (hosted)

Compiled from genuine hosted evidence only. Nothing here is invented. The Gate A decision in the Decision section was made by the human, not by an agent. Results describe one deployment on the dates shown and are not benchmarks.

Result vocabulary: **PASS** (criterion met by recorded evidence), **FAIL**, **UNVERIFIED** (the evidence needed was not collected or cannot be confirmed from the repo). Rows A9 and A10 were UNVERIFIED in the first compilation (agent commit `c7b8737`) and were closed by the human-verified evidence added below.

## Evidence classes

| Class | Meaning | Where |
|---|---|---|
| **Automated** | Raw responses fetched with `curl` by the agent on 2026-12-04 between 10:32:44Z and 10:33:12Z, one bounded sequence. Sanitized (provider routing headers removed, bodies unmodified). | `docs/feasibility/hosted-evidence-5733f84/*.txt` |
| **Human-observed (current)** | `GET /probe/info` reading reported by the human, timestamp 2026-12-04T10:28:11.020537+00:00, after the instrumented deployment. Raw response not stored. | This file, below |
| **Human-verified (closure)** | Browser CORS check, deployment revision confirmation and billing verification reported by the human on 2026-12-04. Screenshots and dashboards are not stored in the repo. | This file, below |
| **Human-observed (historical)** | Browser screenshots about 02:21 to 02:22 IST on 2026-12-04 (about 20:51 to 20:52 UTC on 2026-12-03), revision `d09085a`. Screenshots not in the repo. | `docs/feasibility/gate-a-hosted-observations-d09085a.md` |

## Deployment under test

| Field | Value |
|---|---|
| Render URL (`$RENDER`) | https://ghostproof-backend-rhmi.onrender.com |
| Cloudflare Pages URL (`$PAGES`) | https://ghostproof.pages.dev |
| Git revision deployed (Backend, current run) | `5733f84` (`5733f847d612b4bdd0dd2a835637bcf45a35d85e`). **Human-verified:** the Render dashboard confirms `5733f84` is live; the deployment succeeded in 50.4 s on 2026-12-04. The probe API does not expose its revision, so the agent could not verify it independently. The automated responses are consistent with it (cgroup instrumentation present). |
| Git revision deployed (earlier historical observations) | `d09085abfd4a3ae647f89bab75303fdd7c52fd7c` |
| Frontend revision | `5733f84` on `main`, **human-verified** on the Cloudflare Pages production deployment. |
| Run date and time (UTC) | 2026-12-04, 10:28:11Z (human `/probe/info`), 10:32:44Z to 10:33:12Z (automated sequence), about 10:57Z (human browser check, 16:27 IST) |
| Person who ran it | Human: observation of `/probe/info` and the earlier browser run. Automated sequence: agent, on the human's instruction. |

## Results

| Row | Item | Steps | Result | Measured value | Date | Evidence | Notes |
|---|---|---|---|---|---|---|---|
| A1 | Public Frontend reachability | 9, 10 | PASS | `HEAD $PAGES/` returned 200, `content-type: text/html; charset=utf-8` (automated). Browser round trips to the Backend from the Pages origin: pass 2790 ms, fail 2749 ms, timeout 5338 ms (human, historical). | 2026-12-04 | `hosted-evidence-5733f84/12_frontend.txt`; historical file | The curl client is not logged in to Cloudflare. The page heading and "Backend base URL" line were not captured in this run. The browser run was on Backend revision `d09085a`. A browser re-check against `5733f84` was not done. |
| A2 | FastAPI deployment | 1 | PASS | `GET /health`: 200, `{"status":"ok","busy":false}` | 2026-12-04 | `01_health.txt` | Also 200 and `busy` false in the human's earlier run. |
| A3 | Python 3.12 availability | 2 | PASS | `python_version` `3.12.16`; platform `Linux-6.8.0-1057-aws-x86_64-with-glibc2.36` | 2026-12-04 | `02_info.txt` | Render build log not cross-checked here. |
| A4 | Passing pytest subprocess | 3 | PASS | 200; `outcome` pass; `exit_code` 0; `as_expected` true; `timed_out` false; `elapsed_s` 4.293 | 2026-12-04 | `03_pass.txt` | Historical (d09085a): exit 0, 2.480 s. |
| A5 | Failing pytest subprocess | 4 | PASS | 200; `outcome` fail; `exit_code` 1; `as_expected` true; `elapsed_s` 3.9 | 2026-12-04 | `04_fail.txt` | Historical (d09085a): exit 1, 2.425 s. |
| A6 | Execution timeout enforcement (includes 409 busy check) | 5 | PASS | Timeout: `outcome` timeout, `exit_code` -15, `termination` sigterm, `child_reaped` true, `process_group_gone` true, `as_expected` true, `elapsed_s` 5.011 (under 10). Concurrency: first `POST /probe/timeout` finished `timeout` with `elapsed_s` 5.01; a `POST /probe/pass` sent about 1.5 s later returned 409 `{"detail":{"error":"busy"}}`; `GET /health` afterwards: `busy` false; a later request ran normally. | 2026-12-04 | `05_timeout.txt`, `06_conc_first.txt`, `06_conc_second.txt`, `07_health_after.txt` | Slot recovery is shown by `busy` false after the run. The slot was reused by the earlier sequential probes. |
| A7 | Temp-dir creation and cleanup | 6 | PASS | `temp_dir_removed` true on pass, fail and timeout; `process_group_gone` true on all three | 2026-12-04 | `03`, `04`, `05` | Render Free has no shell. These flags are the available evidence. |
| A8 | Peak memory and elapsed time | 7 | PASS (by the amended criterion, Requirement 19.5) | Verified cgroup v2 lifetime peak `memory.peak` 90,185,728 bytes (after the fail and timeout probes), below 450,000,000. `a8.evidence_sufficient` true on pass, fail and timeout. Server and subprocess both verified in the cgroup. `oom_kill` 0, all event counters 0. `memory.max` 536,870,912. Elapsed: 4.293 s, 3.9 s, 5.011 s. | 2026-12-04 | `03`, `04`, `05`, `06_conc_first` | See "Memory detail" for labels and limits. Render dashboard source is unavailable on the Free plan. `aggregate_peak_memory_measured` stays false (legacy field). |
| A9 | CORS (allowed and disallowed origin) | 8, 10 | PASS | curl (automated): allowed simple `access-control-allow-origin: https://ghostproof.pages.dev`; allowed preflight 200 with that origin and methods `GET, POST, OPTIONS`; disallowed simple: no `access-control-allow-origin`; disallowed preflight 400, no `access-control-allow-origin`. Browser (human-verified): Chrome Incognito from `https://ghostproof.pages.dev`, about 16:27 IST: `GET /health` 200 `status` ok `busy` false, round trip 1105 ms; `POST /probe/pass` 200, exit 0, as expected, server `elapsed_s` 3.832, round trip 4187 ms, temp dir removed, child reaped, process group gone. No CORS errors in the developer console. | 2026-12-04 | `08` to `11` (automated); browser check is human-reported, no stored file | Earlier `ERR_BLOCKED_BY_CLIENT` errors in a normal browser profile did not reproduce in Incognito. **The client-side cause is unconfirmed** (a browser extension or content blocker is likely but not established). They are not CORS errors and do not change this row. |
| A10 | Zero-cost eligibility | 11 | PASS | Human-verified billing check: Render Free compute; no paid Render add-ons or disks; no Render payment method on file; Cloudflare Free plan; no paid Cloudflare resources for GhostProof; no Cloudflare payment method on file. | 2026-12-04 | human-reported, no stored file | Dashboards were checked by the human. The agent has no access to either account. |

Summary: PASS A1 to A10. No FAIL, no UNVERIFIED.

## Memory detail (row A8)

Labels follow `gate-a.md` step 7. `lifetime_peak` is the high-water mark of the whole cgroup (server, subprocesses, page cache) since the cgroup was created. It is an upper bound for that lifetime, not a per-request value, and was never reset. `sampled` is a polling lower bound. `current` is instantaneous.

| Reading (cgroup `8a5edab28263`, v2, namespace root) | `/probe/info` human, 10:28:11Z | `/probe/info` automated, 10:32:45Z | pass | fail | timeout |
|---|---|---|---|---|---|
| `current` (bytes) | 59,334,656 | 60,121,088 | 60,162,048 | 64,237,568 | 64,344,064 |
| `lifetime_peak` (bytes) | 59,613,184 | 85,872,640 | 85,893,120 | 90,185,728 | 90,185,728 |
| `sampled` max current (bytes), samples | n/a | n/a | 85,893,120 (82) | 89,919,488 (75) | 90,021,888 (99) |
| server contained | true | true | true | true | true |
| subprocess contained | not applicable | not applicable | true | true | true |
| `a8.evidence_sufficient` | false | false | true | true | true |

- `/probe/info` runs no subprocess, so `evidence_sufficient` is false there by design (reason: "subprocess containment not checked"). Human and automated values agree on every other field. The peak rose between readings because the peak only grows.
- Container memory limit: 536,870,912 bytes. Not unlimited. All of `low`, `high`, `max`, `oom`, `oom_kill`, `oom_group_kill` were 0 in every reading. `counters_reset` false.
- Supporting values (server only, not aggregate): `own_process_rss_bytes` about 52.1 MB, `own_process_peak_rss_bytes` 52,207,616, `child_maxrss_cumulative_bytes` 52,207,616 in the automated responses. Highest current server RSS in the earlier human run (d09085a): 57,286,656 bytes.
- Not measured: Render dashboard peak (Free plan restriction). Page cache is included in the cgroup peak, so the figure errs high. The cgroup peak covers the whole container lifetime, including the earlier historical probe runs if the container was not restarted.

## Detail values to record

| Value | Reading | Source | Evidence |
|---|---|---|---|
| `python_version` | 3.12.16 | `/probe/info` | `02_info.txt` |
| `platform` | Linux-6.8.0-1057-aws-x86_64-with-glibc2.36 | `/probe/info` | `02_info.txt` |
| pass probe: `elapsed_s`, `temp_dir_removed` | 4.293, true (client time 4.86 s) | `/probe/pass` | `03_pass.txt` |
| fail probe: `elapsed_s`, `temp_dir_removed` | 3.9, true (client time 4.38 s) | `/probe/fail` | `04_fail.txt` |
| timeout probe: `elapsed_s`, `termination`, `child_reaped`, `process_group_gone`, `temp_dir_removed` | 5.011, sigterm, true, true, true | `/probe/timeout` | `05_timeout.txt` |
| 409 busy check: status and body | 409, `{"detail":{"error":"busy"}}` | second call in the concurrency test | `06_conc_second.txt` |
| `child_maxrss_cumulative_bytes` (cumulative since server start, not per call, not an aggregate) | 52,207,616 | probe response `memory` | `03` to `05` |
| `own_process_peak_rss_bytes` (server process only) | 52,207,616 | probe response `memory` | `03` to `05` |
| Aggregate peak memory, Render dashboard reading | Not available (Free plan restricts application metrics) | Render dashboard | none |
| Aggregate peak memory, cgroup v2 lifetime peak | 90,185,728 bytes | `memory.cgroup.lifetime_peak` | `04`, `05` |
| Dashboard time range and graph resolution | Not applicable | | |
| Memory limit compared against (provisional 450 MB), plan size shown on the day | 450,000,000 bytes; Free plan 512 MB, `memory.max` 536,870,912 | cgroup and Render dashboard (human) | `02_info.txt` |
| Allowed origin: `access-control-allow-origin` (simple) | `https://ghostproof.pages.dev` | step 8 | `08` |
| Allowed origin: preflight status and headers | 200; allow-origin `https://ghostproof.pages.dev`; allow-methods `GET, POST, OPTIONS`; max-age 600 | step 8 | `09` |
| Disallowed origin: `access-control-allow-origin` (simple), expected absent | Absent | step 8 | `10` |
| Disallowed origin: preflight status, expected 400 | 400, body "Disallowed CORS origin", no allow-origin | step 8 | `11` |
| Browser console CORS errors (none expected), browser and version | None observed; Chrome Incognito (version not recorded) | step 10 | human-reported |
| Observed first-request latency after idle (optional, observed only, not a hibernation test) | Not measured. The service was already awake. | step 1 | none |
| Render plan, payment method on file, paid add-ons | Free compute; no payment method; no paid add-ons or disks (human-verified) | Render dashboard | human-reported |
| Cloudflare plan, payment method on file, paid add-ons | Free plan; no payment method; no paid resources for GhostProof (human-verified) | Cloudflare dashboard | human-reported |

Other observations: the `HEAD` response from `$PAGES` carries `access-control-allow-origin: *`. That is the Cloudflare Pages static host, not the Backend. The Backend responses showed no `*` origin.

## Decision

| Field | Value |
|---|---|
| Gate A outcome (PASS / FAIL) | **PASS** (all ten criteria satisfied) |
| Decided by (human) | The project owner (human), by written approval to the agent |
| Date | 2026-12-04 |
| Independent verification of hosted execution done | Yes, by the human: browser CORS check, Render and Cloudflare deployment revision check, billing check, and review of the `/probe/info` reading. |
| If FAIL: affected work stopped and deployment decision requested (Requirement 19.8) | Not applicable |
| Notes | The agent compiled the evidence and did not decide. Row A8 passes under the amended Requirement 19.5 (cgroup lifetime peak 90,185,728 bytes below 450,000,000 with verified containment). The Render dashboard peak was unavailable on the Free plan. Evidence is single-deployment measurement, not benchmarks. |
