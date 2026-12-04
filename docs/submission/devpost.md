# Devpost submission text (for the project owner)

Review every line before pasting. Items in [brackets] are for you. The claims below match `docs/limitations.md` and the measured evidence. Do not strengthen them.

## Project name

GhostProof

## Tagline

Your tests pass. Would they catch the bug? Trust evidence, not green checkmarks.

## Inspiration

AI tools now write tests in seconds, and a green run looks like proof. A green run only shows that the tests passed on the code as it is. It does not show whether they would fail if the code were wrong. Mutation testing asks exactly that, but its output is hard to inspect and hard to trust. We wanted the answer as evidence anyone can re-run and compare, not as a score.

## What it does

GhostProof takes one small bundled project with two test suites, a weak one and an improved one. It makes one small mechanical change at a time to the code (swap a comparison, change an `and` or `or`, negate a condition), runs only the tests that claim to cover each requirement, and records which changes the tests notice. A change written in advance, the predeclared controlled challenge, is run and reported separately.

In the reference experiment, 6 generated changes were tried. The claimed tests of the weak suite detected 3 of them. The improved suite detected all 6. The controlled challenge (raising the default attempt limit from 3 to 4) was not detected by the weak suite and was detected by the improved one. The result is a canonical JSON report with a SHA-256 hash of the measured part. The command line re-runs the experiment and compares it with the recorded report, and CI does that on every push (Linux against a report recorded on macOS: identical).

The Counterfactual Workbench is the front page of that evidence. It opens with the 3 of 6 versus 6 of 6 comparison, then lets you pick a mutant and read, in one trace: the requirement, the exact code change, the measured outcome in each suite, and the exact tests that detected it. Parallel Realities, Evidence Flow and every other picture have an equivalent table. Recorded evidence, a live run and an illustrative explanation are labelled differently everywhere.

Scope, stated on the page: this is one bundled synthetic payment-retry module written for the demonstration. It is not your code and it measures nothing about real projects.

## How we built it

With Kiro's spec-driven workflow: 21 requirements with acceptance criteria, a design with numbered correctness properties, and a task plan with human approval points, all in `.kiro/specs/ghostproof-mvp/`. Four steering files in `.kiro/steering/` (product boundaries, engine independence, evidence wording, testing approach) were loaded in every session and shaped the code and the wording. A bounded hook is proposed in `docs/kiro-hook-proposal.md` and deliberately not activated. `docs/submission/kiro-usage.md` has the details.

Architecture (`docs/architecture.md`): a Python 3.12 engine (standard library and pytest only) used by both a command line and a one-run-at-a-time FastAPI Backend, so a hosted result can be compared with a local one. The Frontend is a static React and TypeScript app with handwritten SVG that validates the report and recomputes the evidence hash in the browser. Hosting is free tiers only: Render and Cloudflare Pages. `docs/verification-matrix.md` maps every acceptance criterion to its evidence and marks what is partial or still pending.

## Challenges we ran into

- A test marked `xfail(strict=True)` made pytest report a failure, which a naive classifier counts as a kill. A real-subprocess test caught it, and the classifier now records it as inconclusive.
- pytest 9 drops the file name from test ids under our isolated configuration unless targets are absolute paths.
- Installing the package writes bytecode into the fixture folder, which our integrity check rightly rejects.
- The free Render plan has 0.1 CPU. Hosted runs took 61.41, 66.93 and 66 seconds against our 60 second design target. We report them as target deviations, the project owner accepted them as such, and we did not tune anything to hide them.
- Two languages kept honest: the TypeScript and Python canonical encoders share test vectors, and the browser recomputes the same evidence hash.

## Accomplishments that we're proud of

- Conservative classification: a crash, skip, timeout or setup error can never be counted as a kill. Eleven exact outcome codes.
- The controlled challenge is disclosed as not blind, and nothing was tuned or removed to reach a target.
- The same Evidence_Hash on macOS, in Linux CI and in the hosted run, and the page checks it again in your browser.
- The limits are written down first: a threat model, a limitations page, and a matrix that lists the gaps.

## What we learned

A measurement is only as useful as its limits are clear. Writing the limits first (no coverage claim, no authenticity claim, no sandbox claim) shaped the design.

## What's next

Deferred until after this submission: running a repository you own, more fixtures after human review, and the optional workbench views (Ghost Replay, Evidence Chain, Detection Matrix, test-file differences).

## Built with

Kiro, Python 3.12, pytest, Hypothesis, FastAPI, React, TypeScript, Vite, IBM Plex (SIL Open Font License), GitHub Actions, Render (free), Cloudflare Pages (free).

## Links

- Public application: https://ghostproof.pages.dev
- Repository: https://github.com/ankitks1209/ghostproof (public, MIT)
- Demo video: https://youtu.be/zJtd5dulldg
- Devpost project page: https://devpost.com/software/ghostproof-trust-beyond-tests (submitted by the project owner to Kiroween 2026 on 2026-12-04)
- Gate B record: https://github.com/ankitks1209/ghostproof/blob/main/docs/feasibility/gate-b-results.md
- CI: https://github.com/ankitks1209/ghostproof/actions

## Statements to keep accurate

- It measures detection by the claimed tests on one synthetic example. It does not prove correctness, coverage or authenticity, and it does not say a surviving mutant is a real bug.
- The hosted measurements are one deployment on one day (2026-12-04, Backend revision `36a5c8b`, Frontend `de60313`), not benchmarks. Gate B was decided by the project owner: PASS with documented exceptions. Three hosted runs completed 22 of 22 executions with the same Evidence_Hash and `identical` comparisons, including a report downloaded from a live run in the browser. They took 61.41 s, 66.93 s and 66 s against a 60 s design target, accepted as documented deviations. The cgroup lifetime memory peak was 106 to 112 MB against a 450 MB limit. The zero-cost re-check was confirmed by the owner.
- Do not say that cold start, recovery after hibernation, or reachability of the page while the Backend is asleep were measured. They were not: hibernation could not be established. The owner accepted the recorded reason (Requirement 19.6) and the limitation (Requirement 19.10).
- Runtime limits were not re-tuned. The 90 s health wait and the 25 MiB report retention budget were not validated by measurement (`docs/limits.md`).
- WCAG 2.2 AA is the target, not a certification. Automated checks found no violations in Chrome. No screen reader was used.
- The controlled challenge was not a blind experiment.
