# Gate B decision proposal (decided: Option A, 2026-12-04)

**Outcome:** the project owner selected Option A, PASS with documented exceptions, and confirmed the zero-cost re-check for Render and Cloudflare. The decision is recorded in `docs/feasibility/gate-b-results.md` and the retained defaults in `docs/limits.md`. The text below is the proposal as it was written before the decision.

Prepared 2026-12-04, after the first idle-window cycle. This is a proposal. It is not the decision. The Decision table in `docs/feasibility/gate-b-results.md` is blank and stays blank until the project owner fills it. Task 17.3 stays open. Nothing here changes the frozen frontend (`de60313`), Backend (`36a5c8b`), engine, fixture or evidence.

Basis: Requirement 19.4 to 19.10, task 17.2, and the owner decisions recorded on 2026-12-04 (all three measured durations accepted as documented design-target deviations).

## Criteria

| # | Criterion | Mandatory? | Status | Evidence |
|---|---|---|---|---|
| 19.5 | Reference Run completes on the hosted Backend | yes | **Met**, three runs, 22 of 22 each | `gate-b-hosted-evidence/`, `gate-b-hosted-evidence-cycle1/` |
| 19.5 | Hosted Evidence_Payload identical to the CLI and to the recorded report | yes | **Met**, all comparisons `identical`, hash `31c51b18…` | same |
| 19.5 | Concurrent request rejected with 409 `busy` and the active run id | yes | **Met**, two runs | `gate-b-results.json` in both folders |
| 19.5 | Frontend and Backend release compatibility | yes | **Met**, schema major 1, engine 0.1.0 | same |
| 19.5 | Report size recorded | yes | **Recorded**, 34,240 B in all three runs | same |
| 19.5, 19.7 | Aggregate peak memory against 450,000,000 B, with sufficient cgroup evidence | yes | **Met**: 111,538,176 B and 106,057,728 B lifetime peaks, evidence sufficient, containment true, event counters 0. The value is a lifetime upper bound, not per request, and sampled memory was not measured. | `run_metadata` of the Reports |
| 15.1 | Run accepted within 2 s (provisional) | provisional limit | **Met**, 0.418 s and 0.411 s (owner-reported 0.434 s) | `gate-b-results.json` |
| 19.7 | Duration compared with the 60 s design target | comparison recorded | **Target deviation, accepted by the owner**: 61.41 s, 66.93 s, 66 s | `gate-b-results.md` |
| — | Execution_Timeout (30 s) and Run_Deadline (10 min) not exceeded | yes | **Met**: no execution timed out and no run came near the deadline. Per-execution times are not in the Report, so no maximum per execution was measured. | Reports |
| 19.6 | Cold-start time and recovery after hibernation, or the reason the measurement could not be taken | yes (the reason is acceptable) | **NOT MEASURED**: hibernation could not be established. The reason is recorded: the one first request after attempted inactivity took 1.10 s, which a running service gives, and any traffic before the request would have reset the 15 minute idle clock. | `first-request-latency.txt`, `gate-b-manual-runbook.md` |
| 19.10 | Frontend reachable while the Backend sleeps | yes | **NOT MEASURED on production.** The Pages site is static and returned 200 to a request that does not call the Backend. The recorded-evidence path was checked locally with no Backend configured. Not observed on production with the Backend asleep. | `docs/ui-verification/`, runbook step 9 |
| 20.6 / step 10 | Zero-cost re-check (Render Free, Cloudflare Free, no payment method, no add-on) | yes | **NOT MEASURED.** Needs a look at two dashboards. No idle window and no hosted request required. | none yet |
| 17, 18 | Browser live run and download identical | acceptance step | **Observed, met** (Chrome version, counts shown and console output not supplied) | `gate-b-hosted-evidence-cycle1/browser/` |
| 19.9 | Validated values recorded before they become defaults | after a pass | **Open**, see Task 17.3 below | — |

## Outstanding criteria and what they mean for release

1. **Zero-cost re-check (mandatory, unmet).** This is the one outstanding item that is both mandatory and quick (a few minutes, dashboards only). Gate B should not be recorded as PASS without it. Release implication: if both dashboards show Free with no payment method and no add-on, nothing blocks release on this item. If either shows a charge or a paid add-on, that is a failed mandatory criterion and Requirement 19.8 applies: stop and request a deployment decision.
2. **Cold start and recovery after hibernation (19.6).** Requirement 19.6 accepts a recorded reason in place of a measurement. The reason above is genuine, so the item can be closed as NOT MEASURED with that reason, without a pass being claimed for it. Release implication: the 90 s health wait stays a provisional value that no measurement validated. If a real cold start takes longer than 90 s, a visitor sees "Backend: unavailable" with a Retry button, and the recorded evidence stays usable. No public claim about cold-start time should be made.
3. **Frontend while the Backend sleeps (19.10).** Not observed on production. Release implication: the claim "recorded evidence works with no Backend" rests on the architecture (static site, bundled evidence) and on local checks, not on a hosted observation with the Backend asleep. State it that way in the submission. A later verified idle window would close it.
4. **Task 17.3 (19.9).** It writes validated values to `ghostproof/engine/config.py` and `docs/limits.md`, and only after your approval. What the measurements support: Execution_Timeout 30 s (no timeouts in three runs), Run_Deadline 600 s (runs took 61 to 67 s), memory limit 450,000,000 B (peaks 106 to 112 MB), Run-start 2 s (0.41 to 0.43 s). What they do not support: the health wait (no cold start measured) and the report retention budget (25 MiB, proposed in the design, no measurement). Release implication: leaving every default unchanged and recording the evidence is the lowest-risk choice for submission. Changing a default needs a code change and a new frontend or backend revision, which would unfreeze the measured deployment. Task 17.3 stays open until you approve.

## Options

| Option | When it is available | What it means |
|---|---|---|
| **A. PASS with documented exceptions** | After the zero-cost re-check is met and you accept the 19.6 reason and the 19.10 limitation | Records that every mandatory criterion with a measurement is met, three durations are accepted deviations, and cold start, recovery and sleeping-Backend reachability are NOT MEASURED with reasons. Does not claim those three were measured. |
| **B. Hold** | Now | Leaves Gate B undecided. Submit with the "not recorded" wording already in the README and Devpost text. |
| **C. FAIL** | Only if the zero-cost re-check fails | Triggers Requirement 19.8. No evidence so far supports it. |

Recommendation: do the zero-cost re-check, then choose A or B. Both are consistent with every statement already in the README and the Devpost text, which describe the measurements and do not say Gate B passed.

## Text for the Decision table, if you choose A (edit before using)

| Field | Value |
|---|---|
| Gate B outcome (PASS / FAIL) | PASS with documented exceptions |
| Decided by (human) | [your name] |
| Date | [date] |
| Notes | Mandatory criteria met: reference Run 22 of 22 (three runs), hosted versus CLI and recorded `identical`, 409 `busy`, compatibility, memory 106,057,728 B and 111,538,176 B lifetime peaks against 450,000,000 B with sufficient evidence, zero-cost re-check [met on the date above]. Durations 61.41 s, 66.93 s and 66 s accepted as documented design-target deviations. Not measured, with reasons: cold start and recovery after hibernation (hibernation not established), Frontend reachability while the Backend sleeps (not observed on production). Measurements of one deployment on one day, not benchmarks. |

If you choose B, leave the table blank. Do not tick task 17.2 or 17.3 in `tasks.md` unless you decide and approve.
