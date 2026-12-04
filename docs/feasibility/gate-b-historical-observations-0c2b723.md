# Hosted experiment observations at revision 0c2b723 (historical, human-reported)

Status: **historical evidence. It is not Gate B, and it is not a measurement of the final release.** The project owner reported these observations after independently verifying a hosted run of revision `0c2b723`. The agent did not take them, and no raw hosted files are stored in the repository. Treat them as the owner's recorded statement. Gate B for the final release is measured separately with `scripts/gate_b.py` and recorded in `docs/feasibility/gate-b-results.md` (not yet filled in).

## Reported values

| Item | Reported value |
|---|---|
| Revision | `0c2b723` |
| Evidence_Hash | `31c51b18b3f4172d98e1a1aed332df079a9b56c4276609a756e42c5077cd1ecb` (equal to the Recorded_Report) |
| CLI comparison with the recorded report | `identical`, exit code 0 |
| Executions | 22 of 22 completed |
| Weak suite | 3 of 6 generated mutants killed |
| Improved suite | 6 of 6 generated mutants killed |
| CC-1 | SURVIVED in weak, KILLED in improved |
| Discarded mutants | 0 |
| Cleanup failures | none reported |
| Report size | 32,618 bytes |
| Engine duration | 63 seconds (design target: 60 seconds) |

## How these relate to the requirements

- The first eight rows agree with the committed Recorded_Report (same Evidence_Hash, 6 mutants, 22 executions) and with the local and CI runs. A hosted Run reaching the same hash supports the reproducibility claim of Requirement 11.7 for this Fixture. It is one observation.
- **Report size.** 32,618 bytes is consistent with the local range of 32,574 to 32,761 bytes. The differences come from `run_metadata`, which is not hashed.
- **Duration: 63 s against the 60 s design target.** This is a **target deviation**, not on its face a mandatory acceptance failure. Requirement 19.7 requires the measured duration to be compared with the 60 second design target and recorded as a single-deployment measurement. The 60 second figure is a design target and a provisional value. The mandatory limits are the Execution_Timeout (30 s per execution) and the Run_Deadline (10 minutes, provisional), and the reported run was far inside both. Requirement 19.8 says that a failed Gate item stops the affected work and requires a human decision. Whether a 3 second overshoot counts as a Gate B failure, an accepted deviation, or a reason to change the target is the owner's decision at Gate B. This document does not make it.
- The engine takes about 3 seconds on a development laptop. The hosted figure reflects the Free plan's 0.1 CPU. Twenty-two pytest start-ups dominate the time.

## What is still to be measured for the final release

Aggregate peak memory (cgroup evidence), cold start and recovery, hosted-versus-CLI comparison of the final release, the 409 check, release compatibility, and frontend reachability while the Backend sleeps. See `docs/feasibility/gate-b.md`. Nothing here may be copied into the Gate B results as if it were a final-release measurement.

Final-release hosted measurements (revision `36a5c8b`, 2026-12-04) are in `docs/feasibility/gate-b-results.md`. They are kept separate from this historical observation.
