# Runtime limits and their evidence status

Written for Task 17.3 after the owner's Gate B decision of 2026-12-04 (PASS with documented exceptions). **No default was changed.** Every value below is the value already in the code. The code comments still say "provisional", and this file does not claim that any limit was validated beyond what is stated in the "Evidence" column. All measurements are from one deployment (Render Free, Backend revision `36a5c8b`) on one day, not benchmarks.

| Limit | Value in use | Where | Evidence | Status |
|---|---|---|---|---|
| Execution_Timeout | 30 s per execution | `ghostproof/engine/config.py` | Three hosted runs, 22 executions each, no execution timed out. Per-execution durations are not recorded in the Report, so no maximum per execution was measured. | Not exceeded in 66 executions. Not validated as a measured maximum. |
| Run_Deadline | 600 s (10 min) per Run | `config.py` | Hosted runs took 61.41 s, 66.93 s and 66 s. | Not approached. The value is an upper bound, not a measured maximum. |
| Memory limit | 450,000,000 B | `config.py`, `docs/feasibility/gate-b-results.md` | cgroup v2 lifetime peaks of 111,538,176 B and 106,057,728 B, with sufficient evidence (containment true, event counters 0). The peak is a lifetime upper bound of the whole container, not per request. Sampled memory was not measured. | Met by measurement. |
| Run-start response | 2 s | `gate-b-results.md` | 0.418 s and 0.411 s (owner-reported 0.434 s) | Met by measurement. |
| Report size | cap 5 MiB | `config.py` | 34,240 B in all three hosted runs | Far below the cap. |
| Output, record and diagnostic caps | 64 KiB, 2 MiB, 4 KiB | `config.py` | No cap was reported as reached in the recorded Reports | Not validated by a dedicated measurement. |
| Health wait before "unavailable" | 90 s | `frontend/src/api/availability.ts` (`HEALTH_WAIT_MS`) | **None.** A cold start was not measured because hibernation could not be established. | **Not validated.** If a real cold start takes longer, the page shows "Backend: unavailable" with a Retry button and the recorded evidence stays usable. Make no public claim about cold-start time. |
| Status poll interval | 2 s | `availability.ts` (`POLL_MS`) | Used in all hosted runs without error | In the approved 1 to 5 s range. |
| Report retention | latest 5 terminal Reports and a 25 MiB size budget | `ghostproof/backend/controller.py` (`MAX_RETAINED_REPORTS`, `RETENTION_BUDGET_BYTES`, marked provisional in code), `design.md` | The budget (5 times the 5 MiB Report cap) was proposed in the design, not measured. A Report was 34,240 B in all hosted runs, so the bound was never approached. State is in process memory only. | **Not validated by measurement.** Retained as the design default. |

## What this does and does not claim

- It records the values in use and the evidence for each. It does not say that unmeasured limits were experimentally validated.
- Changing any value needs a code change and a new Backend or Frontend revision, which would no longer be the measured deployment. That is outside this release.
