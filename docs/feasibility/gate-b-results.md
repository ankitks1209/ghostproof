# Gate B results (hosted)

Measurements of one deployment on one day (2026-12-04, UTC), taken from `scripts/gate_b.py` against the production Backend. They are not benchmarks. **The Gate B decision below is blank. No agent marks Gate B passed.** Items not measured are labelled NOT MEASURED and need the human steps in `docs/feasibility/gate-b.md`.

Result wording: "meets provisional limit" (a mandatory limit was met), "TARGET DEVIATION (human decides)" (a design target was missed), "FAILED" (a mandatory acceptance criterion failed; none recorded), "NOT MEASURED".

## Deployment under test

| Field | Value |
|---|---|
| Render URL | https://ghostproof-backend-rhmi.onrender.com |
| Cloudflare Pages URL | https://ghostproof.pages.dev |
| Git revision deployed | `36a5c8baf842f65480332184b6d5408a7686d1fd` (Backend, from `GET /api/v1/health`, version 0.1.0). No change to application code, frontend, contracts, packaging or evidence between this revision and the current HEAD. The Pages deployment revision was not re-read in this check. |
| Run date and time (UTC) | 2026-12-04, script window 15:11:36Z to 15:12:42Z |
| Person who ran it | Saved evidence: an AI agent ran `scripts/gate_b.py` once on the owner's instruction. The project owner also ran the script separately; their numbers (below) are human-reported and their output files are not saved in the repository. |

Saved files, with checksums: `docs/feasibility/gate-b-hosted-evidence/` (see its `README.md`). The `local-cli-report.json` there comes from a local macOS CLI Run, not from the hosted deployment.

## Results

| Item | Requirement | Result | Measured value | Evidence | Notes |
|---|---|---|---|---|---|
| Run accepted within 2 s (provisional) | 15.1 | meets provisional limit | 202 in 0.418 s (owner-reported run: 0.434 s) | `docs/feasibility/gate-b-hosted-evidence/gate-b-results.json` | Network and server time seen by one client. |
| Reference Run duration versus 60 s target (client-observed) | 19.5, 19.7 | TARGET DEVIATION (accepted by the owner, see below) | 61.41 s client-observed (25 polls at 2 s). Report timestamps 15:11:37Z to 15:12:38Z (about 61 s, 1 s resolution). | `docs/feasibility/gate-b-hosted-evidence/gate-b-results.json`, `docs/feasibility/gate-b-hosted-evidence/hosted-report.json` | Misses the design target by about 1.4 s. The mandatory limits are the 30 s Execution_Timeout and the 10 minute Run_Deadline (provisional), and no execution timed out. The historical 63 s observation at `0c2b723` is separate. The owner accepted it as a documented target deviation (see "Owner decisions recorded"). |
| Aggregate peak memory versus 450,000,000 bytes (cgroup `memory.peak`, evidence_sufficient) | 19.5, 19.7 | meets provisional limit | 111,538,176 B lifetime peak (owner-reported run: 111,419,392 B) | `docs/feasibility/gate-b-hosted-evidence/hosted-report.json` (`run_metadata.cgroup_memory`) | cgroup v2, evidence_sufficient true, server and child processes contained, memory events all 0 including oom_kill, `memory.max` 536,870,912 B. The value is a lifetime peak of the container, not per request, so it is an upper bound that includes any earlier runs on the same container. No sampled memory was taken (not measured). |
| Report size | 19.5 | meets provisional limit | 34,240 B | `docs/feasibility/gate-b-hosted-evidence/gate-b-results.json` | |
| Concurrent request rejected with 409 `busy` and the active run id | 19.5 | meets provisional limit | 409 `busy`; active run id `e0a8024b-cbb3-4da1-b549-8b04ec3dd0db` matched the accepted run | `docs/feasibility/gate-b-hosted-evidence/gate-b-results.json` | |
| Frontend and Backend release compatibility (engine version, schema major) | 19.5 | meets provisional limit | compatible, schema major 1 | `docs/feasibility/gate-b-hosted-evidence/gate-b-results.json` | The script checks the Backend side. The Pages bundle was not re-opened in this check. |
| Hosted Evidence_Payload versus CLI Evidence_Payload (`compare`) | 19.5 | meets provisional limit | identical to the local CLI Report and to the Recorded_Report; Evidence_Hash `31c51b18b3f4172d98e1a1aed332df079a9b56c4276609a756e42c5077cd1ecb` | `docs/feasibility/gate-b-hosted-evidence/hosted-report.json`, `docs/feasibility/gate-b-hosted-evidence/local-cli-report.json` | 22 of 22 executions completed; no cleanup failures; no discards. This is an integrity check and change detection, not proof of authenticity. |
| Cold-start time | 19.6 | NOT MEASURED (hibernation not established) | Observed first-request latency 1.102882 s (HTTP 200, about 19:58 UTC) after attempted inactivity | `docs/feasibility/gate-b-hosted-evidence-cycle1/first-request-latency.txt` | Not a confirmed cold start: nothing shows the service was asleep, and the latency is what a running service gives. The earlier 0.482 s and 0.469 s script latencies are likewise not hibernation tests. Needs a verified idle window (runbook). |
| Recovery after hibernation | 19.6 | NOT MEASURED as recovery (run observed) | A Run started one minute after the request above completed 22 of 22, `identical` to the CLI and recorded reports, 409 matched, client-observed 66.93 s | `docs/feasibility/gate-b-hosted-evidence-cycle1/recovery/` | Hibernation was not established, so this is a second hosted run on the same revision, not a recovery measurement. See the additional runs below. |
| Frontend reachable while the Backend sleeps | 19.10 | NOT MEASURED | | | Step 9, in a private window during sleep. |
| Browser live run and download identical | 17, 18 | observed, meets (owner-run) | Live run from `https://ghostproof.pages.dev` in Chrome, completed. Downloaded Report: Evidence_Hash `31c51b18…`, `evidence_source` live, 34,240 B, `identical` to the recorded report | `docs/feasibility/gate-b-hosted-evidence-cycle1/browser/` | Chrome version, the execution counts shown and the console output were not supplied, so they are not recorded. 66 s between recorded timestamps (20:02:05Z to 20:03:11Z). |
| Zero-cost eligibility re-check | 20.6 | confirmed by the owner (2026-12-04) | Render Free and Cloudflare Free, no payment method or add-on, as confirmed by the owner | none stored in the repository | Owner confirmation. The agent cannot see the dashboards and has no capture of them. |

Observation, not a failure: the Report `run_id` (`490f058e-40c7-4eb7-8868-6ab0d62159d3`) differs from the API run id (`e0a8024b-...`). The engine generates the Report id. `run_id` is in the unhashed `run_metadata`. No code was changed.

Not run: no extra hosted run, regeneration of reference evidence, redeploy or code change was made for this record.

## Additional measurements, 2026-12-04 about 19:58 to 20:03 UTC (added; the measurements above are unchanged)

Taken by the project owner against the same Backend revision `36a5c8baf842f65480332184b6d5408a7686d1fd`. Files and local checks: `docs/feasibility/gate-b-hosted-evidence-cycle1/README.md`.

| Item | Value | Source |
|---|---|---|
| First-request latency after attempted inactivity | 1.102882 s, HTTP 200. Observed latency, not a confirmed cold start | `docs/feasibility/gate-b-hosted-evidence-cycle1/first-request-latency.txt` |
| Script run (19:59:02Z) | 202 in 0.411 s; 409 `busy` with the matching active run id; 22 of 22; client-observed 66.93 s (27 polls); report 34,240 B; hosted versus CLI and versus recorded `identical`; compatible; script first-request latency 0.469 s | `docs/feasibility/gate-b-hosted-evidence-cycle1/recovery/gate-b-results.json` |
| Browser live run (20:02:05Z to 20:03:11Z) | completed; downloaded Report `identical` to the recorded Report and to the script Report; Evidence_Hash `31c51b18b3f4172d98e1a1aed332df079a9b56c4276609a756e42c5077cd1ecb` recomputed from the payload locally | `docs/feasibility/gate-b-hosted-evidence-cycle1/browser/` |
| Memory, both runs | cgroup lifetime peak 106,057,728 B against 450,000,000 B; `evidence_sufficient` true; server and child containment true; all event counters 0 including `oom_kill`; `memory.max` 536,870,912 B; sampled memory not measured | the `run_metadata` of both Reports |
| Cleanup and failure | `cleanup_failures` empty, no failure, `run_status` completed in both | the same |
| Run duration against the 60 s design target | 66.93 s client-observed (script), 65 s and 66 s between recorded timestamps. Target deviation, mandatory limits met (no execution timed out, far inside the 10 minute Run_Deadline). The owner accepted these as well on 2026-12-04 (see "Owner decisions recorded"). | as above |

Across the three hosted runs of 2026-12-04 the client-observed duration was 61.41 s, 66.93 s and (browser) 66 s between recorded timestamps. These are single-deployment measurements on a 0.1 CPU free instance, not benchmarks.

Restart indicator, not a timed measurement: the lifetime peak was 111,538,176 B at 15:12 UTC and is 106,057,728 B at 19:59 UTC. `memory.peak` cannot fall inside one cgroup, so the Backend's cgroup was recreated between those runs. The time and duration of any sleep are not known.

## Owner decisions recorded (not the Gate B decision)

| Date (UTC) | Decision | Condition and scope |
|---|---|---|
| 2026-12-04 | The 61.41 s client-observed run (about 1.4 s over the 60 s design target) is accepted as a **documented design-target deviation**, not a failure of a mandatory acceptance criterion. | Given by the project owner in the release instruction. It holds only while the mandatory limits are met. Measured so far: no execution timed out (Execution_Timeout 30 s), the Run finished far inside the Run_Deadline (10 min, provisional), memory 111,538,176 B against 450,000,000 B with sufficient cgroup evidence, 409 `busy` matched, hosted Evidence_Payload identical to the CLI and to the recorded report. The zero-cost re-check is not measured yet, so the acceptance is conditional on it. The deviation is disclosed wherever the duration is quoted. |
| 2026-12-04 (later) | The 66.93 s client-observed run and the 66 s (between recorded timestamps) browser run are accepted as documented design-target deviations too, not mandatory acceptance failures. This covers all three measured durations: 61.41 s, 66.93 s and 66 s. | Same condition as above: the mandatory limits hold (they do in all three runs) and the deviation is disclosed wherever a duration is quoted. If genuine hibernation cannot be established, the cold-start and hibernation-specific checks stay NOT MEASURED. Nothing is passed on their behalf. |

The Gate B decision is recorded under "Decision" below. A confirmed cold start, recovery after hibernation and Frontend reachability while the Backend is in confirmed hibernation remain NOT MEASURED and are not represented as verified. The browser live run was observed (see above).

## Decision

Recorded from the project owner's instruction on 2026-12-04, after the proposal in `docs/feasibility/gate-b-decision-proposal.md`.

| Field | Value |
|---|---|
| Gate B outcome (PASS / FAIL) | **PASS with documented exceptions** (Option A) |
| Decided by (human) | Project owner |
| Date | 2026-12-04 (UTC) |
| If FAIL: affected work stopped and deployment decision requested (Requirement 19.8) | Not applicable. No mandatory criterion with a measurement failed. |
| Notes | Mandatory criteria met: three hosted reference Runs, 22 of 22 each; hosted Evidence_Payload identical to the CLI and to the recorded report; 409 `busy` with the matching run id; release compatibility; lifetime memory peaks of 111,538,176 B and 106,057,728 B against 450,000,000 B with sufficient evidence; the zero-cost re-check for Render and Cloudflare, **confirmed by the owner** (no dashboard capture is stored in the repository, and the agent cannot see the dashboards). Accepted deviations: durations of 61.41 s, 66.93 s and 66 s against the 60 s design target. Not measured, with the owner's explicit acceptance: cold start and recovery after hibernation, because hibernation could not be established (Requirement 19.6 allows a recorded reason; the reason is above), and Frontend reachability while the Backend is in confirmed hibernation (Requirement 19.10, which has no "or the reason" clause, so this item passes only through the owner's acceptance and stays Partial in the matrix). Observed, not verified as a cold start: a first-request latency of 1.102882 s. Measurements of one deployment on one day, not benchmarks. Task 17.3: existing defaults retained, recorded in `docs/limits.md`, unmeasured limits not claimed as validated. |
