# Devpost submission text (draft for the project owner)

Review every line. Replace the bracketed items. Keep the claims as they are.

## Project name

GhostProof

## Tagline

Would your tests notice? Trust evidence, not green checkmarks.

## Inspiration

AI tools now write tests quickly, and a green run looks like proof. A green run only shows that the tests passed on the code as it is. It says nothing about whether they would fail if the code were wrong. Mutation testing asks that question, but its output is hard to inspect and hard to trust. We wanted the answer as evidence anyone can re-run, not as a score.

## What it does

GhostProof takes a small bundled project and two test suites for it, a weak one and an improved one. It makes one small mechanical change at a time to the code (swap a comparison, flip an `and`/`or`, negate a condition), runs only the tests that claim to cover each requirement, and records which changes the tests notice. It also runs one change written in advance, the predeclared controlled challenge, and reports it separately.

In the reference experiment, 6 generated changes were tried. The weak suite noticed 3, the improved suite noticed all 6. The controlled challenge (raising the default attempt limit from 3 to 4) slipped past the weak suite and was caught by the improved one. The result is a canonical JSON report with a SHA-256 hash of the measured part. The command-line tool re-runs the experiment and compares it, and CI does the same on every push (Linux against a report recorded on macOS: identical).

The Counterfactual Workbench shows the same evidence as a strip of outcomes, the source with the exact change, the two suites side by side, and a flow from weak outcome to improved outcome. Every picture has an equivalent table.

## How we built it

We used Kiro's spec-driven workflow: requirements with acceptance criteria, a design, and a task plan with human approval points. The spec lives in `.kiro/specs/ghostproof-mvp/`, project steering in `.kiro/steering/`, and a bounded hook is proposed in `docs/kiro-hook-proposal.md` (not activated). The engine is Python 3.12 using only the standard library and pytest. The Backend is FastAPI with one run at a time. The Frontend is React and TypeScript with handwritten SVG. Hosting uses free tiers only (Render and Cloudflare Pages). `docs/verification-matrix.md` maps every acceptance criterion to its evidence and marks what is only partly verified or still pending.

## Challenges we ran into

- A test marked `xfail(strict=True)` made pytest report a failure, which a naive classifier would count as a kill. A real-subprocess integration test caught it, and the classifier now records it as inconclusive.
- pytest 9 drops the file name from test IDs under our isolated configuration unless targets are absolute paths.
- Installing the package writes bytecode into the fixture folder, which our integrity check rightly rejects. We now ignore bytecode caches explicitly and build without them.
- The free Render plan has 0.1 CPU. The owner-reported hosted run took 63 seconds against our 60 second design target. We record that as a target deviation and leave the decision to the owner.
- Keeping two languages honest: the TypeScript encoder and the Python encoder share test vectors, and the browser recomputes the same evidence hash.

## Accomplishments that we're proud of

- Conservative classification: a crash, skip, timeout or setup error can never be counted as a kill. Eleven exact outcome codes are preserved.
- The controlled challenge is disclosed as not blind, and nothing was tuned or removed to reach the targets.
- Reproducibility across machines: the same Evidence_Hash on macOS, in Linux CI, and in the owner's hosted run.
- Honest limits written down: a threat model, a limitations page, and a requirements matrix that lists the gaps.

## What we learned

A measurement is only as useful as its limits are clear. Writing the limits first (no coverage claim, no authenticity claim, no sandbox claim) shaped the design.

## What's next

- Finish Gate B on the final release: cold start, aggregate memory and run time on the free host. [owner to fill in after measuring]
- Optional workbench features we did not build: Ghost Replay, Evidence Chain, Detection Matrix, test-file differences.
- More fixtures, only after they are human-reviewed.

## Built with

Kiro, Python 3.12, pytest, Hypothesis, FastAPI, React, TypeScript, Vite, IBM Plex (SIL Open Font License), GitHub Actions, Render (free), Cloudflare Pages (free).

## Links to fill in

- Public application: https://ghostproof.pages.dev
- Repository: https://github.com/ankitks1209/ghostproof
- Demo video: [owner to add]
- CI run: https://github.com/ankitks1209/ghostproof/actions/runs/47352129591 (first green run; link the latest one instead if you prefer)

## Statements to keep accurate

- It measures detection by the claimed tests on one synthetic example. It does not prove correctness, coverage or authenticity.
- Gate B is [owner to fill in: passed / not passed / deviation accepted]. Do not state it before it is recorded.
- WCAG 2.2 AA is the target, not a certification.
