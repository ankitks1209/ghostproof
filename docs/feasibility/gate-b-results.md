# Gate B results (hosted)

Template. A human fills this in while following `docs/feasibility/gate-b.md`. Agents must not fill in values or mark Gate B passed. Record only hosted measurements here, not values from `gate-b-local-dryrun.json`. Results describe one deployment on the dates shown and are not benchmarks.

## Deployment under test

| Field | Value |
|---|---|
| Render URL | |
| Cloudflare Pages URL | |
| Git revision deployed to each | |
| Run date and time (UTC) | |
| Person who ran it | |

## Results

Result is PASS, FAIL or NOT MEASURED (with the reason in Notes).

| Item | Requirement | Result | Measured value | Evidence | Notes |
|---|---|---|---|---|---|
| Run accepted within 2 s (provisional) | 15.1 | | | | |
| Reference Run duration versus 60 s target (client-observed) | 19.5, 19.7 | | | | |
| Aggregate peak memory versus 450,000,000 bytes (cgroup `memory.peak`, evidence_sufficient) | 19.5, 19.7 | | | | |
| Report size | 19.5 | | | | |
| Concurrent request rejected with 409 `busy` and the active run id | 19.5 | | | | |
| Frontend and Backend release compatibility (engine version, schema major) | 19.5 | | | | |
| Hosted Evidence_Payload versus CLI Evidence_Payload (`compare`) | 19.5 | | | | |
| Cold-start time | 19.6 | | | | |
| Recovery after hibernation | 19.6 | | | | |
| Frontend reachable while the Backend sleeps | 19.10 | | | | |
| Browser live run and download identical | 17, 18 | | | | |
| Zero-cost eligibility re-check | 20.6 | | | | |

## Decision

| Field | Value |
|---|---|
| Gate B outcome (PASS / FAIL) | |
| Decided by (human) | |
| Date | |
| If FAIL: affected work stopped and deployment decision requested (Requirement 19.8) | |
| Notes | |
