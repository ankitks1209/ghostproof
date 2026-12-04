# Demo script (target about 2 minutes 50 seconds, hard limit 3 minutes)

Record at 1440 pixels wide, in a private Chrome window, on `https://ghostproof.pages.dev`. Everything below is on screen in the deployed build. Say only what the screen shows. If you do the Gate B cold-start measurement, record the video after it: opening the page wakes the Backend.

## Before recording (5 minutes)

- Private window. Close other tabs and notifications. No private data on screen.
- Wait for the page to settle (the comparison blocks animate in once). The badge says "Recorded evidence", revision `4e59e35`.
- Terminal open in the repository with `.venv` ready. Run the CLI once beforehand so you know the time it takes.
- The live run is optional (see the end). The recorded path needs no Backend.

## Script

| Time | On screen | Say (in your own words) |
|---|---|---|
| 0:00 to 0:20 | Hero: "Your tests pass. Would they catch the bug?" and the two rows of blocks, 3/6 and 6/6 | "Green checkmarks say your tests passed. They don't say whether the tests would notice if the code were wrong. GhostProof makes small controlled changes to code and records which ones the tests detect. Here is the same set of six changes against two test suites: the weak suite's claimed tests detected three, the improved suite detected all six." |
| 0:20 to 0:32 | Point at the scope line under the blocks, then click **Explore the experiment** | "This runs on one small synthetic payment-retry module made for this demo. It is not real-world code, and everything here is recorded evidence." |
| 0:32 to 0:55 | Mutation DNA | "Each column is one change. Top row weak suite, bottom row improved. A filled dot means the claimed tests detected it. A violet ring means they did not. The thread between them is solid when the outcome changed." |
| 0:55 to 1:10 | Click **Start with a mutant the weak suite missed**. The Lens opens on the changed line | "I'll start with one the weak suite missed. The tool shows the exact change in the source: `500 <= error.status` becomes `500 < error.status`." |
| 1:10 to 1:40 | The trace under the code: requirement, code change, measured outcomes, tests | "The trace connects four things. The requirement: server statuses 500 to 599 are transient. The code change. The measured outcome: survived in the weak suite, detected in the improved suite. And the exact test that detected it: the improved suite's `test_server_status_range_is_transient` with the case 500. The tag on the explanation says it is illustrative, not measured: with this change, the weak suite stays green." |
| 1:40 to 1:55 | Parallel Realities (right panel) | "Four states: original and changed code, in each suite. The original code passes in both. With the change the weak suite passes and the improved suite fails." |
| 1:55 to 2:15 | Scroll to Evidence Flow | "Same mutants, two suites: three were detected by both, three only by the improved suite. Every picture has an equivalent table." Mention the controlled challenge, shown separately: "This one change was written in advance. It was not a blind experiment, and the report comes from the official runner with nothing tuned." |
| 2:15 to 2:35 | Provenance tab, **Download JSON**, then the terminal command below | "The report is canonical JSON with a SHA-256 hash of the measured part. The page recomputes it in the browser. Anyone can re-run the experiment locally and compare." Show `identical`. |
| 2:35 to 2:50 | Limitations tab, then the hero | "It measures what the claimed tests detect on one synthetic example. It does not prove correctness or coverage, a hash is an integrity check and not proof of who made it, and it is not a security sandbox. Trust evidence, not green checkmarks." |

If the take runs over 2:55, cut the Evidence Flow paragraph first, then the Parallel Realities paragraph.

Terminal command for the comparison (edit the file name to your download, or use the CLI output):

```bash
.venv/bin/python -m ghostproof.cli run payment_retry --out /tmp/my-report.json
.venv/bin/python -m ghostproof.cli compare evidence/recorded/payment_retry.json /tmp/my-report.json
```

The last line must be `identical`. The CLI run takes a few seconds on a laptop. Cut the wait in editing and say so.

## Live run (optional, only if you verified it that day)

The hosted Backend is on a free plan. After idle it needs about a minute to wake, and the measured runs took 61 to 67 seconds against a 60 second design target (accepted as deviations). If you show it, say that: "On the free tier this takes about a minute." Show the real counts ("N of 22 executions finished") and **Open in workspace**. The badge changes to "Live run". If the Backend is asleep or the run fails, show the "Backend: starting" or "unavailable" message. That is a real, designed state and the recorded evidence stays usable. Do not film a live segment unless the Gate B manual steps have passed for you.

## Do not say

- "proves", "guarantees", "certified", "100%", "coverage", "bug-free", or that a surviving change is a real bug.
- That the hash proves who made the report, or that the app is secure or sandboxed.
- That Gate B passed, unless you have recorded that decision.
- That the design is certified accessible. The honest line: WCAG 2.2 AA is the target, and automated checks found no violations in Chrome.
- That the optional features exist (Ghost Replay, Evidence Chain, Detection Matrix, file diffs). They are not built.

## Fallbacks

- Backend sleeping: stay in recorded mode.
- A console warning from a browser extension: use a private window.
