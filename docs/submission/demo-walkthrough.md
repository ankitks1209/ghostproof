# Demo walkthrough (target: 2 minutes 40 seconds, hard limit 3 minutes)

Record the screen at 1440 pixels wide in the recorded-evidence view. Everything below exists in the current build. Say only what the screen shows.

## Before recording (the human, 5 minutes)

- Open `https://ghostproof.pages.dev` in a private window. Confirm the badge says "Recorded evidence" with revision `4e59e35`.
- Have a terminal open in the repository with `.venv` ready.
- Decide about the live segment (see "Live run" below). Do not film it unless Gate B step 6 passed for you that day.
- Close other tabs. Turn off notifications. No private data should be on screen.

## Script

| Time | Screen | Say (adapt in your words) |
|---|---|---|
| 0:00 to 0:12 | Page title, "Would your tests notice?", wordmark | "Green checkmarks tell you your tests passed. They don't tell you whether your tests would notice if the code were wrong. GhostProof tests that." |
| 0:12 to 0:35 | Mutation DNA strip | "Each column is one small change to the code, like turning a greater-or-equal into a greater-than. The top row is a weak test suite, the bottom row is an improved one. A filled dot means the tests noticed. A hollow violet ring means the change slipped through." Point at the three hollow rings in the Weak row. |
| 0:35 to 1:05 | Press **Next ghost** (or click the first ring). The Lens shows `payment/retry.py` with the selected line and the counterfactual card | "This change: `attempt >= self.max_attempts` becomes `attempt > self.max_attempts`. The weak suite never tries the third attempt, so it passes anyway. The improved suite does, and fails. Same change, two suites, two different answers." |
| 1:05 to 1:25 | Parallel Realities (right panel) | "The original code passes in both suites. With the change, the improved suite fails on these specific tests. These are measured phase results, not a summary." |
| 1:25 to 1:50 | Dock: Evidence Flow, then **Tables** briefly | "Same mutants, two suites: three were noticed by both, three were noticed only by the improved suite. Every picture has a table with the same numbers." Then point to the separate controlled challenge. "This one change was written in advance. I should be upfront: I tried it once with a throwaway script before freezing it, so it is not a blind test. The report comes from the official runner and nothing was tuned." |
| 1:50 to 2:15 | Provenance tab, then **Download JSON**; switch to the terminal and run `ghostproof compare` (see below) | "The report is canonical JSON with a SHA-256 hash of the measured part. Anyone can re-run the experiment locally and compare." Show `identical`. |
| 2:15 to 2:32 | Limitations tab | "It measures what the claimed tests detect on one small synthetic example. It does not prove correctness or coverage, the hash detects changes but doesn't prove who made it, and it isn't a security sandbox." |
| 2:32 to 2:40 | Wordmark | "Trust evidence, not green checkmarks." |

Terminal command for the comparison (after downloading a report, or after running the CLI):

```bash
.venv/bin/python -m ghostproof.cli run payment_retry --out /tmp/my-report.json
.venv/bin/python -m ghostproof.cli compare evidence/recorded/payment_retry.json /tmp/my-report.json
```

Expected last line: `identical`. The run takes a few seconds on a laptop. Cut the wait in editing, and say that you did.

## Live run (optional, only if verified that day)

The hosted Backend is on a free plan. After idle it needs about a minute to wake, and the owner-reported run at revision `0c2b723` took 63 seconds against a 60 second design target. If you show it, say so: "On the free tier this takes about a minute." Show the real counts as they appear ("N of 22 executions finished") and then **Open in workspace**. Do not speed it up without saying so. If the Backend is asleep or the run fails, show the "Backend starting" or "unavailable" message instead. That is also a real, designed state, and the recorded evidence stays usable.

## Do not say

- "proves", "guarantees", "certified", "100%", "coverage", "bug-free", or that survivors are real bugs.
- That the hash proves who made the report, or that the app is secure or sandboxed.
- That Gate B passed, unless the owner has recorded it.
- That the design is certified accessible. The honest line is: WCAG 2.2 AA is the target and automated checks found no violations in Chrome.
- That the optional features exist (Ghost Replay, Evidence Chain, Detection Matrix, file diffs). They are not built.

## Fallbacks

- Backend sleeping: stay in recorded mode. It needs no Backend.
- Browser console shows an extension warning (an ad blocker blocked a request earlier in a normal profile): film in a private window.
