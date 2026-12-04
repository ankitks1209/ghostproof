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
| Cold-start time | 19.6 | NOT MEASURED | | | Needs the Backend idle for at least 16 minutes (step 7). The 0.482 s first-request latency in the script is not a cold start. |
| Recovery after hibernation | 19.6 | NOT MEASURED | | | Step 8, after step 7. |
| Frontend reachable while the Backend sleeps | 19.10 | NOT MEASURED | | | Step 9, in a private window during sleep. |
| Browser live run and download identical | 17, 18 | NOT MEASURED | | | Step 6. The script checks the API only. |
| Zero-cost eligibility re-check | 20.6 | NOT MEASURED | | | Step 10. |

Observation, not a failure: the Report `run_id` (`490f058e-40c7-4eb7-8868-6ab0d62159d3`) differs from the API run id (`e0a8024b-...`). The engine generates the Report id. `run_id` is in the unhashed `run_metadata`. No code was changed.

Not run: no extra hosted run, regeneration of reference evidence, redeploy or code change was made for this record.

## Owner decisions recorded (not the Gate B decision)

| Date (UTC) | Decision | Condition and scope |
|---|---|---|
| 2026-12-04 | The 61.41 s client-observed run (about 1.4 s over the 60 s design target) is accepted as a **documented design-target deviation**, not a failure of a mandatory acceptance criterion. | Given by the project owner in the release instruction. It holds only while the mandatory limits are met. Measured so far: no execution timed out (Execution_Timeout 30 s), the Run finished far inside the Run_Deadline (10 min, provisional), memory 111,538,176 B against 450,000,000 B with sufficient cgroup evidence, 409 `busy` matched, hosted Evidence_Payload identical to the CLI and to the recorded report. The zero-cost re-check is not measured yet, so the acceptance is conditional on it. The deviation is disclosed wherever the duration is quoted. |

This does not pass Gate B. Cold start, recovery, Frontend reachability while the Backend sleeps, the browser live run and the zero-cost re-check are still NOT MEASURED. Run them in the order in `docs/feasibility/gate-b-manual-runbook.md`.

## Decision

| Field | Value |
|---|---|
| Gate B outcome (PASS / FAIL) | |
| Decided by (human) | |
| Date | |
| If FAIL: affected work stopped and deployment decision requested (Requirement 19.8) | |
| Notes | |
