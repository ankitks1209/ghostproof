# Limitations

This page is the single place for what GhostProof does not claim. The README, the Frontend and every Report point here. Each statement below is also required by the requirements (numbers in brackets).

## The fixed Limitations_Statement

Every Report carries this text unchanged, and the Frontend shows it under **Limitations**:

> GhostProof measures fault detection by the claimed tests on one synthetic experiment. It does not prove correctness or complete requirement satisfaction, does not infer line coverage, and does not classify surviving mutants as equivalent or non-equivalent. Baseline stability sampling does not prove the tests are free of flakiness. Integrity checks and evidence hashes detect changes relative to reviewed inputs and do not establish authenticity.

## What the evidence means

- **Detection is not coverage.** A mutant counts as KILLED when a claimed test fails on it. GhostProof reports no line-coverage figure and infers none (10.10).
- **Survivors are not classified.** A SURVIVED mutant was "not detected by the claimed tests". GhostProof does not decide whether it is an equivalent mutant (10.9).
- **Requirement-associated is not requirement-specific.** A mutant is associated with a requirement because the manifest links the symbol that contains it to that requirement. That does not prove the tests, or the mutant, are specific to the requirement (5.10).
- **Stability sampling is not a flakiness proof.** Two passing baseline samples show the claimed tests passed twice on the unmodified code. They do not show the tests are free of flakiness (7.5).
- **One synthetic experiment.** The bundled Fixture is a small, newly written payment-retry module with two hand-written test suites. Its results say nothing about any other code base (1.7).
- **CC-1 was not a blind experiment.** A throwaway script ran the generated mutants and CC-1 against both suites before the human froze CC-1. The measured Report comes only from the official runner, and nothing was tuned or removed to reach the targets (`docs/fixtures/payment_retry.md`).

## What hashes and checks mean

- **Integrity checks detect change, not forgery (1.11, 11.12, 18.15).** File digests, the manifest digest, the production-code digest and the Evidence_Hash show that content differs from what was reviewed or recorded. They do not show who produced it. A person who can edit the repository can edit the Report and recompute its hash. A verified Fixture_Snapshot shows consistency with the digests in the Report, not authenticity.
- **Checksums and CI are not tamper-proof security (13.5).** They give reproducibility and change detection. CI compares a fresh Report with the recorded one. It cannot detect an attacker who also changes the workflow or the recorded Report.
- **Identical results are not guaranteed for unstable code (11.13).** Reproducibility is tested only for the bundled, reviewed, deterministic Fixture under matching Comparable_Inputs, and only when no Report contains TIMEOUT, INFRASTRUCTURE_ERROR, NOT_RUN, UNSTABLE_BASELINE or a not-run baseline (11.7). For flaky, unstable or timing-dependent executions GhostProof makes no promise that two Runs agree.

## What isolation means

- **Subprocesses and Disposable_Copies give repeatability and bounded resource use. They are not secure sandboxing (14.7).** See `docs/threat-model.md`.
- **CORS is not authorization (14.9).** The allowed-origins setting only tells browsers which pages may read responses. Anyone can call the API directly.

## Accessibility

- **WCAG 2.2 Level AA is the target, not a certification (17.16).** Automated checks (axe-core, rendered contrast, target sizes, a keyboard path in Chrome) found no violations at the time of testing, but no accessibility audit, screen-reader test or user test has been done. See `docs/ui-design.md`, section 7.

## Measurements

- **Gate values describe one deployment on one day.** They are not benchmarks. The hosting limits (30 s Execution_Timeout, 10 minute Run_Deadline, 450 MB, 60 s design target, 90 s health wait) are provisional defaults until Gate B is decided by the human.
- **The lifetime memory peak is an upper bound.** It is the high-water mark of the whole container since it started, includes page cache, and is not a per-request figure. It is never reset by GhostProof.
