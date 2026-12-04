---
inclusion: always
---

# Product boundaries and non-goals

GhostProof is a verification workbench for one bundled, human-reviewed Fixture. It measures which small code changes a set of claimed tests notices and reports the result as canonical, hash-verified evidence.

## In scope for the MVP

- The bundled `payment_retry` Fixture, its weak and improved suites, and the predeclared controlled challenge CC-1.
- Three mutation families only: Comparison_Replacement, Boolean_Connector_Replacement, Boolean_Negation.
- One shared engine used by the CLI and the Backend. A six-operation Backend API. A static Frontend with recorded and live evidence.
- Zero-cost hosting only (Render Free, Cloudflare Pages Free, GitHub Actions). No database, accounts, authentication service or paid runtime AI.

## Non-goals (do not add them)

- Running arbitrary repositories, uploaded code, user-supplied tests, or any path, command, marker expression or execution parameter from a client.
- General Git or dependency governance, line-coverage measurement, equivalent-mutant detection, or any claim that tests are "good" or code is "correct".
- Secure sandboxing. Subprocesses and disposable copies give repeatability only (`docs/threat-model.md`).
- More Fixtures, more mutation families, Ghost Replay, Evidence Chain, Detection Matrix, test-file differences, Evidence Threads, a detailed execution timeline, or any K4 to K6 item, unless the human approves them as new scope.

## Decisions that belong to the human

Gate A and Gate B outcomes, CC-1 and the Fixture content, approval of measured values before they become configuration defaults, deployments, activating hooks, creating the public repository, the video and the submission. An agent prepares evidence and procedures. It never marks a gate passed.

## Frozen design

The Counterfactual Workbench in `docs/ui-design.md` is approved and frozen. Do not invent visual tokens or restyle it. The only open item is the value of `bone-2`, which was mapped to `#A8A196` and is flagged for confirmation.
