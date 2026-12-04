---
inclusion: always
---

# Testing approach

- **Real subprocesses for execution behaviour.** The classifier is pure and tested with properties (Hypothesis, default example counts). Every reconciliation row is also checked against the pinned pytest in a real subprocess (`tests/engine/test_runner_integration.py`). A property generator must be shown to reach KILLED and SURVIVED, or it proves nothing.
- **Priority tests are not optional:** manifest round-trip, classifier precedence, gating and totality, mutation determinism, localization and ID independence, outcome accounting and Report round-trip, real-subprocess reconciliation, atomic admission, and the reproducibility check.
- **Evidence is pinned.** `tests/engine/test_recorded_evidence.py` pins the approved digests. The Requirement 21 tests assert the official runner's Report and were written after CC-1 was frozen.
- **Cross-language agreement.** The Frontend (`npm test`, Node's built-in runner) recomputes the Evidence_Hash and uses the shared Canonical_JSON vectors. `npm run verify:evidence` builds the loader as Vite bundles it and checks the exact bytes.
- **Browser checks are not unit tests.** `frontend/scripts/browser-checks/` drives real Chrome with puppeteer-core, axe-core and a contrast measurement from a temporary folder. State what was and was not run. Do not claim Firefox, Safari or screen-reader results.
- **CI** (`.github/workflows/ci.yml`) runs the tests, the reference Run, the comparison with the Recorded_Report, the snapshot and contract staleness checks, and the Frontend build.
- **Run each suite once at a checkpoint.** Do not re-run the full suite between minor edits. Run the focused tests for the changed area.
- **Gate B is human-controlled.** Local dry runs of `scripts/gate_b.py` prove the script. They are labelled "not hosted evidence".
- Use only the project-local `.venv` and `node_modules`. Add no runtime dependency without approval. Test-only tools live in a temporary folder.
