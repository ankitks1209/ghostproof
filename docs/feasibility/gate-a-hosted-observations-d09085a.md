# Gate A hosted observations: historical, revision d09085a

Status: **historical, human-observed evidence. Not a measurement of any later commit.** This file does not fill `gate-a-results.md`, does not mark any Gate A row PASS or FAIL, and does not mark Gate A passed. Only the human decides that (see `gate-a.md`).

## Provenance

| Field | Value |
|---|---|
| Deployed git revision | `d09085abfd4a3ae647f89bab75303fdd7c52fd7c` |
| Collected | 2026-12-04, about 02:21 to 02:22 IST (2026-12-03 about 20:51 to 20:52 UTC) |
| Method | Human-observed, through the browser probe page. Evidence is browser screenshots. |
| Frontend | https://ghostproof.pages.dev |
| Backend | https://ghostproof-backend-rhmi.onrender.com |
| Screenshot files | Not stored in this repository. Paths unavailable. |
| Recorded in repo from | The human's written report to the agent. The agent did not take these readings. |

These are single-deployment observations, not benchmarks. The cgroup instrumentation did not exist on this revision, so none of these readings include cgroup data.

## Observed values

| Item | Observation |
|---|---|
| Render deployment | Free plan deployment succeeded. |
| Runtime | Python 3.12.16 on Linux. |
| `GET /health` | HTTP 200, `status` ok, `busy` false. Browser round trip 1018 ms. |
| `GET /probe/info` | HTTP 200. Browser round trip 321 ms. |
| `POST /probe/pass` | HTTP 200, exit code 0. Server `elapsed_s` 2.480. Browser round trip 2790 ms. |
| `POST /probe/fail` | HTTP 200, exit code 1. Server `elapsed_s` 2.425. Browser round trip 2749 ms. |
| `POST /probe/timeout` | HTTP 200, exit code -15, termination SIGTERM. Server `elapsed_s` 5.010. Browser round trip 5338 ms. |
| All three execution probes | `as_expected` true, temporary directory removed, child reaped, process group gone. |
| Production CORS origin | `https://ghostproof.pages.dev` |
| Highest observed current server RSS | 57,286,656 bytes (server process only, a current reading, not a peak and not an aggregate). |
| Aggregate peak memory | **Not measured.** |
| Render Free dashboard | Confirmed a 512 MB memory limit. Application memory metrics are restricted to paid plans, so the dashboard source was unavailable. |

## Reported without recoverable detail

| Item | State |
|---|---|
| Concurrency check (second request while one runs, expected HTTP 409 `busy`) | Reported successful by the human. Exact status, body and timing are not recoverable. **Detailed measurements unavailable.** |
| Disallowed-origin CORS checks (simple request and preflight) | Reported successful by the human. Exact header values and preflight status are not recoverable. **Detailed measurements unavailable.** |

## What this means for A8

Row A8 (peak memory) had no aggregate figure on `d09085a`, and the dashboard cannot supply one on the Free plan. The cgroup v2 evidence added after this revision is the intended replacement source. It must be measured on a new deployment and recorded as a new measurement with its own revision.
