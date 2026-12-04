# Proposed Kiro hook (not activated)

Status: **proposal only.** The hook is not created in `.kiro/hooks/` and is not enabled. A human activates it after review (task 18.4).

## Definition

| Field | Value |
|---|---|
| Name | Engine fast tests on save |
| Trigger | A file is saved under `ghostproof/engine/` or `ghostproof/fixtures/` (file patterns `ghostproof/engine/**/*.py` and `ghostproof/fixtures/**`) |
| Action | Run the command below and report failures in the chat |
| Command | `.venv/bin/python -m pytest tests/engine -q -x` |
| Timeout | 120 seconds, after which the command is stopped and the hook reports a timeout |
| Working directory | The repository root, with the project-local `.venv` |

## Why it is bounded

- **Narrow trigger.** Only saves in two directories fire it, not every file.
- **Fast scope.** `tests/engine` took 38 seconds on the development laptop (379 tests, including the real-subprocess integration tests, measured once on 2026-12-04). The Backend, the Frontend and the browser checks are not part of it.
- **Hard time limit.** 120 seconds, then it stops.
- **Fail fast.** `-x` stops at the first failure.
- **Read-only effect.** It only runs tests. It writes nothing except pytest's own cache, which is ignored by git, and it calls no network service.
- **No cascade.** The hook does not edit files, commit, push or start other hooks.
- **Frozen evidence stays protected.** `tests/engine/test_recorded_evidence.py` and `test_payment_retry_fixture.py` fail if the Fixture, CC-1 or the recorded Report change, so a stray save cannot silently alter the frozen experiment.

## Risks to review before activating

- Saving the Fixture while pytest is running can make the registry see a changed file. The test run then fails and shows why. That is the intended behaviour.
- A slow machine could hit the timeout. Raise it only with a reason.

## How to activate (human)

Create the hook in the Kiro hooks panel with the values above. Do not copy it into `.kiro/hooks/` from this file.
