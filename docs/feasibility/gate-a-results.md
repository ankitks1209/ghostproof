# Gate A results (hosted)

Template. A human fills this in while following `docs/feasibility/gate-a.md`. Agents must not fill in values or mark Gate A passed. Leave a cell blank until it is measured. Record only hosted measurements here, not values from `gate-a-local.json`. Results describe one deployment on the dates shown and are not benchmarks.

## Deployment under test

| Field | Value |
|---|---|
| Render URL (`$RENDER`) | |
| Cloudflare Pages URL (`$PAGES`) | |
| Git revision deployed to each | |
| Run date and time (UTC) | |
| Person who ran it | |

## Results

Result is PASS, FAIL, or NOT MEASURED (with the reason in Notes).

| Row | Item | Steps | Result | Measured value | Date | Evidence (path or link) | Notes |
|---|---|---|---|---|---|---|---|
| A1 | Public Frontend reachability | 9, 10 | | | | | |
| A2 | FastAPI deployment | 1 | | | | | |
| A3 | Python 3.12 availability | 2 | | | | | |
| A4 | Passing pytest subprocess | 3 | | | | | |
| A5 | Failing pytest subprocess | 4 | | | | | |
| A6 | Execution timeout enforcement (includes 409 busy check) | 5 | | | | | |
| A7 | Temp-dir creation and cleanup | 6 | | | | | |
| A8 | Peak memory and elapsed time | 7 | | | | | |
| A9 | CORS (allowed and disallowed origin) | 8, 10 | | | | | |
| A10 | Zero-cost eligibility | 11 | | | | | |

## Detail values to record

| Value | Reading | Source | Evidence |
|---|---|---|---|
| `python_version` | | `/probe/info` | |
| `platform` | | `/probe/info` | |
| pass probe: `elapsed_s`, `temp_dir_removed` | | `/probe/pass` | |
| fail probe: `elapsed_s`, `temp_dir_removed` | | `/probe/fail` | |
| timeout probe: `elapsed_s`, `termination`, `child_reaped`, `process_group_gone`, `temp_dir_removed` | | `/probe/timeout` | |
| 409 busy check: status and body | | terminal 2 call in step 5 | |
| `child_maxrss_cumulative_bytes` (cumulative since server start, not per call, not an aggregate) | | probe response `memory` | |
| `own_process_peak_rss_bytes` (server process only) | | probe response `memory` | |
| Aggregate peak memory, Render dashboard reading | | Render Metrics page | |
| Dashboard time range and graph resolution | | Render Metrics page | |
| Memory limit compared against (provisional 450 MB), plan size shown on the day | | Render dashboard | |
| Allowed origin: `access-control-allow-origin` (simple) | | step 8 | |
| Allowed origin: preflight status and headers | | step 8 | |
| Disallowed origin: `access-control-allow-origin` (simple), expected absent | | step 8 | |
| Disallowed origin: preflight status, expected 400 | | step 8 | |
| Browser console CORS errors (none expected), browser and version | | step 10 | |
| Observed first-request latency after idle (optional, observed only, not a hibernation test) | | step 1 | |
| Render plan, payment method on file, paid add-ons | | Render dashboard | |
| Cloudflare plan, payment method on file, paid add-ons | | Cloudflare dashboard | |

## Decision

| Field | Value |
|---|---|
| Gate A outcome (PASS / FAIL) | |
| Decided by (human) | |
| Date | |
| Independent verification of hosted execution done | |
| If FAIL: affected work stopped and deployment decision requested (Requirement 19.8) | |
| Notes | |
