# UI design: frozen product outline (Task 14 not complete)

Status: **partial.** This file records only the product design frozen by the human in the Counterfactual Workbench review. Visual tokens (colors, typography, spacing, motion), detailed layouts, and tool-measured contrast values are **not yet decided**. They are recorded at Task 14. Nothing here is a frontend implementation.

## Product

- Product: GhostProof. Wordmark: gh○stpr●●f. Accessible name: GhostProof.
- Theme: Night Bench. Tagline: "Would your tests notice?" Positioning: "Trust evidence, not green checkmarks."
- Feel: a professional developer's repository verification workspace, not a generic analytics dashboard.

## Mandatory MVP interface

Night Bench workspace; Repository Explorer (fixture source and requirement-linked file information); Mutation DNA (classified mutation outcomes); Ghost Lens (original and mutated source with verified context); Parallel Realities (weak versus improved outcomes); Evidence Flow (transitions between the two suites); accessible tables with equivalent data; recorded and live evidence modes; explicit availability, validation, provenance and error states.

Optional, in priority order: Ghost Replay, Evidence Chain, Detection Matrix, test-file differences. Deferred: Evidence Threads, Detailed Execution Timeline, K4 to K6.

## Report and visualization invariants

- All counts and outcomes are per requirement. Global totals, if present, count unique mutant IDs with per-requirement breakdowns.
- Preserve all 11 exact outcome codes and their reasons.
- Keep CC-1 separate from generated mutation counts, adequacy, and main Flow totals.
- Do not pair two independent reports. Loading a different report resets selection. Invalid reports show no partial results.
- Recorded evidence stays available when the backend is unreachable.
- No illustrative data in the production bundle. No simulated measurements, progress, or execution results.
- Replay, if implemented, makes no network requests and cannot modify report bytes.
- Predictions are evaluated only when both outcomes are KILLED or SURVIVED. There is no prediction score.
- Replay default selection searches across all requirements: weak-survived/improved-killed first, then the reverse transition, then both conclusive, then executed in at least one suite, then executed CC-1. Within each group use requirement ID order, then mutant inventory order.
- Every visualization has an accessible table alternative.
- Fixture context is shown only from a verified Fixture_Snapshot (Requirement 18.13). Durations only from measured metadata, labelled "between recorded timestamps".
