# Fixture contract: payment_retry

Synthetic fixture. The code is not real payment code. It demonstrates the GhostProof method on one small module with a weak and an improved test suite.

## Requirements and semantics

- **PAY-001.** Only transient failures are retried. A failure is *transient* when it is not marked permanent (`permanent` is false) **and** either its `code` is one of `timeout`, `network`, `rate_limited` or its `status` is from 500 to 599 inclusive. The `permanent` flag always wins over a transient code or status. Associated symbol: `RetryPolicy.is_transient`.
- **PAY-003.** A payment is attempted at most 3 times in total. `attempt` is the 1-based number of the attempt that has just failed. `should_retry(attempt, error)` is true only when `attempt` is below the limit and the error is transient. After attempt 3 fails there is no retry, so the limit counts total attempts, not retries. The limit defaults to `DEFAULT_MAX_ATTEMPTS = 3` and a policy can be created with another `max_attempts`. Associated symbol: `RetryPolicy.should_retry`.

## Controlled_Challenge CC-1 (human-approved and frozen)

| Field | Value |
|---|---|
| File | `payment/retry.py` |
| Change | `DEFAULT_MAX_ATTEMPTS = 3` becomes `DEFAULT_MAX_ATTEMPTS = 4` |
| Target requirement | PAY-003 |
| SHA-256 of the unmodified file | `36bc93440d5351b4d719c65f3d2afca75e7f1caaf5a383f6969f879fd6717997` |
| SHA-256 of the exact bytes of the modified file (CC-1) | `69cc0a9f9371a79b96166cdc1ea1ed0eca5815e70e9679c020e3ffc766b4ad73` |
| Distinct from every generated mutant | Yes. A test compares the CC-1 bytes with the bytes of all 6 generated mutants. |
| Approved and frozen by | The project owner (human), 2026-12-04 |

Disclosure: **CC-1 is not a blind experiment.** Before the freeze, a throwaway script (not the Test_Runner) applied the generated mutants and CC-1 to the bundled code and ran both suites. It showed the weak suite passing and the improved suite failing under CC-1 and under three generated mutants. The fixture and CC-1 were reviewed with that knowledge. The measured Report comes only from the official runner, which classifies results independently. The mutation inventory is not tuned to the targets, and no unfavourable Outcome is removed.

Changing CC-1, the production file, or either test file after this freeze is a new human-reviewed Fixture revision (Requirement 6.7). A test pins the digests above.

## Requirement 21 targets

Targets, not results. The measured Report decides. Demonstration tests assert them only against the real runner output, and a missed target means the fixture is revised through human review, never that a Report is altered.
