# How Kiro was used

Facts only. Each statement points at a file in the repository.

## Spec first

The project was run as a Kiro spec in `.kiro/specs/ghostproof-mvp/`: `requirements.md` (21 requirements with acceptance criteria), `design.md` (architecture, data model and numbered correctness properties) and `tasks.md` (the task plan, with `[HUMAN]` tasks for approvals, deployment and submission). The plan was executed phase by phase. Tasks were marked done only with evidence and several stopped at human approval points: the Gate A deployment feasibility decision, the frozen controlled challenge CC-1 and the Fixture content, the approved UI design, the measured values that become configuration defaults, and every deployment.

The spec changed when reality required it. Examples that are in the files: Requirement 19.5 was amended so that the cgroup v2 `memory.peak` lifetime peak, with its sufficiency conditions, is the memory evidence, and the "Depends" ordering of the documentation tasks was waived by the owner to write them before Gate B.

## Steering that every session loaded

`.kiro/steering/` holds four rule files that worked as guardrails during the whole build:

| File | Effect |
|---|---|
| `product-boundaries.md` | Kept the MVP to one Fixture, three mutation families and six Backend operations. Optional features (Ghost Replay, Evidence Chain, Detection Matrix, K4 to K6) stayed unbuilt. |
| `engine-independence.md` | One run path shared by the CLI and the Backend. The engine imports only the standard library and pytest. |
| `evidence-wording.md` | The wording the UI and documents use ("detected by the claimed tests", "target deviation", "recorded evidence", "illustrative"). It also bans claims of correctness, coverage and authenticity. This is why the interface labels every explanation as measured or illustrative. |
| `testing-approach.md` | Real-subprocess tests for execution behaviour, a generator that must reach both KILLED and SURVIVED, run each suite once at a checkpoint, no new runtime dependency. |

## Steering the build while it ran

The owner redirected the work with short messages during long builds: a correction to a Gate A blocker, the decision to freeze CC-1, the visual-design corrections after a human review of the deployed page, and the product-led hero. Each was folded into the running task without restarting the plan.

## Hook

`docs/kiro-hook-proposal.md` defines one bounded hook (engine fast tests on save, 120 second timeout). It is a proposal. Nothing is in `.kiro/hooks/`, and a human decides whether to activate it.

## Not used

Optional independent QA with Kiro Crew (task 18.6) was not run. No claim about it is made.

## What Kiro changed in the outcome

- Requirements with testable criteria made the verification matrix possible: 207 criteria, each with a test, a document, CI or a recorded human decision, and the unverified ones listed instead of ticked.
- The task plan's human gates stopped the build where a decision was not an agent's to make, and the hosted measurements are recorded as measurements, not as a pass.
