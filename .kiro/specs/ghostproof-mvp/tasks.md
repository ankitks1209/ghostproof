# Implementation Plan: GhostProof MVP

## Overview

This plan implements the approved requirements and design in seven phases. Implementation languages come from the design: Python 3.12 (stdlib `ast`, pytest, FastAPI) for the Verification_Engine, CLI, and Backend, and TypeScript with React and Vite for the Frontend.

1. Deployment Feasibility Gate A (hosted probe, first milestone).
2. Verification_Engine and CLI, ending in the real weak-versus-improved experiment.
3. Backend API.
4. Human-led UI/UX design approval (stop point).
5. Frontend implementation of the approved design.
6. Deployment Feasibility Gate B (full hosted acceptance).
7. Quality assurance and release.

Every task lists its objective, dependencies (`Depends`), scope, completion criteria (`Done when`), verification evidence (`Evidence`), stop conditions where needed (`Stop`), and requirement IDs. Each task builds on the previous ones and ends wired into the engine, CLI, Backend, or Frontend, so no orphaned code remains.

Ground rules for every task:
- Use a project-local virtual environment (`.venv`) and project-local `node_modules`. Do not modify global Python, Node, or shell configuration, existing Codex settings, or unrelated projects.
- Zero additional spending. Use only free tiers.
- Provisional numeric limits (Execution_Timeout 30 s, Run_Deadline 10 min, 450 MB, 2 s, 90 s, 1–5 s polling, 64 KiB / 2 MiB / 4 KiB / 5 MiB output caps, 25 MiB retention budget) are configuration defaults pending Gate B. Do not present them as measured.
- Tasks marked **[HUMAN]** need a person: hosted deployment, account eligibility checks, approvals, video, submission. A coding agent prepares the code, scripts, and procedures; it does not deploy, activate hooks, or submit.

## Schedule and Scope Cutoffs

All times are IST. These are proposed planning targets, not commitments.

| Cutoff | Target | Must be done | If missed, cut (in this order) |
|---|---|---|---|
| C1 | Dec 3, 12:00 | Gate A recorded (task 2) | Hosting decision by a human. No engine or Backend feature work proceeds without a pass or an approved alternative. |
| C2 | Dec 3, 23:00 | Engine and CLI produce the real experiment and the Recorded_Report (task 11) | Optional `*` engine tests other than the priority set; extra mutation example cases beyond the required list. |
| C3 | Dec 4, 06:00 | Backend API with atomic admission (task 13) | Optional API integration test breadth (keep 404/409/422 cases); retention size-budget tests beyond one eviction case. |
| C4 | Dec 4, 08:00 | UI design approved (task 14) | If approval is late, ship the functional Frontend with a minimal neutral style that meets the accessibility criteria, and record that decision. |
| C5 | Dec 4, 16:00 | Frontend functional states, Recorded_Report, download (task 16) | Responsive polish, the optional component tests, and decorative motion. The Recorded_Report view, all availability states, the Report validator, and accessibility basics are must-ship. |
| C6 | Dec 4, 19:00 | Gate B recorded (task 17.2) | Cold-start measurement may be recorded as "not measured" with the reason (Requirement 19.6). |
| C7 | Dec 4, 22:00 | Internal submission: public repo, URL, video, Devpost (task 19) | Kiro Crew QA (18.6). |
| — | Dec 5, 03:30 | Official deadline | Buffer only. Do not start new work. |

**Must-ship core:** Gate A, the payment-retry Fixture, the full engine pipeline, the CLI `run` and `compare` commands, the committed Recorded_Report, the six API endpoints with atomic admission, the Frontend with recorded and live evidence and every required state, Gate B, the CI reproducibility check, README and limitations, MIT license, steering, the hook definition (not activated), and the video.

**Priority tests (must keep, not marked optional):** manifest round-trip (Property 5), classifier precedence, gating, and totality (Properties 19–21), mutation determinism, localization, and ID independence (Properties 10, 11, 14), outcome accounting and report round-trip (Properties 22–24), real-subprocess reconciliation tests, atomic admission (Property 28), and the reproducibility check (Property 26). Hypothesis is a development-only dependency with default example counts.

## Tasks

### Phase 1 — Deployment Feasibility Gate A

- [x] 1. Build the Gate A probe and project skeleton
  - [x] 1.1 Create the project structure and local toolchain
    - Objective: establish the repository layout from the design with an isolated Python 3.12 environment.
    - Depends: none.
    - Scope: `pyproject.toml` (Python `>=3.12,<3.13`; runtime dependency pytest only for `ghostproof.engine`; optional extras `backend` = FastAPI and uvicorn, `dev` = Hypothesis and httpx); a pinned lock or constraints file covering pytest, pluggy, iniconfig, packaging; empty packages `ghostproof/engine`, `ghostproof/cli`, `ghostproof/backend`, `ghostproof/fixtures`; directories `contracts/`, `docs/`, `docs/feasibility/`, `tests/`, `probe/`; `frontend/` Vite React TypeScript scaffold; MIT `LICENSE`; `.gitignore` (`.venv`, `node_modules`, `dist`, `.pytest_cache`); a `Makefile` or `scripts/` entry points for `test`, `lint`, `build-frontend`.
    - Done when: `python3.12 -m venv .venv` plus an editable install succeeds; `python -c "import ghostproof.engine"` works with only the runtime dependencies installed; `npm run build` in `frontend/` produces static files.
    - Evidence: command output pasted into the task notes; `python --version` shows 3.12.x from `.venv`.
    - Stop: if Python 3.12 is not available without changing global installations, stop and ask the human how to obtain it.
    - _Requirements: 12.5, 20.1, 20.3_

  - [x] 1.2 Implement the hosted probe backend
    - Objective: prove that the host can run bounded pytest subprocesses.
    - Depends: 1.1.
    - Scope: `probe/app.py`, a minimal FastAPI app separate from `ghostproof/backend`, binding `$PORT`, with CORS restricted to a configured origin list. Endpoints run fixed, bundled probe tests only: one passing pytest subprocess, one failing pytest subprocess, and one test that sleeps past a short probe timeout. Each subprocess uses `sys.executable`, `start_new_session=True`, the environment allowlist from the design, a temp directory removed in `finally`, and `os.killpg` SIGTERM→SIGKILL on timeout. Responses report the exit code, elapsed time, peak child memory (`resource.getrusage(RUSAGE_CHILDREN)`) and own RSS, whether the temp directory was removed, and the Python version. The probe accepts no input that selects code or parameters.
    - Done when: the three probe calls return pass, fail, and timeout respectively on the local machine, and the temp directory is gone after each call.
    - Evidence: local JSON responses saved to `docs/feasibility/gate-a-local.json`.
    - _Requirements: 19.2, 19.3, 8.7, 8.8, 14.5_

  - [x] 1.3 Implement the probe frontend
    - Objective: prove public static hosting and cross-origin calls from the Frontend.
    - Depends: 1.1.
    - Scope: a single page in `frontend/` that reads the Backend base URL from a Vite build-time variable (`VITE_API_BASE_URL`), calls the probe endpoints, and prints the results as text. No visual design work.
    - Done when: `npm run build` succeeds and the page shows probe results against a locally running probe.
    - Evidence: build output and a text capture of the page results.
    - _Requirements: 20.1, 20.2, 19.2_

  - [x] 1.4 Add deployment configuration files
    - Objective: keep hosting configuration separate from application code.
    - Depends: 1.1.
    - Scope: `render.yaml` (one free web service, Python 3.12, start command binding `$PORT`, single worker, allowed-origins environment variable; start command initially points at the probe); Cloudflare Pages settings documented in `deploy/cloudflare-pages.md` (build command, output directory, `VITE_API_BASE_URL`).
    - Done when: the files exist outside `ghostproof/` and `frontend/src/`, and they name only free plans.
    - Evidence: file listing and a review note confirming the free plan names.
    - _Requirements: 20.3, 20.5, 20.6_

  - [x] 1.5 Write the Gate A procedure and results template
    - Objective: make Gate A documented and repeatable.
    - Depends: 1.1.
    - Scope: `docs/feasibility/gate-a.md` with numbered steps and a pass/fail table with measured-value columns for every item in Requirement 19.2: public Frontend reachability, FastAPI deploy, Python 3.12, passing subprocess, failing subprocess, timeout enforcement, temp-dir creation and cleanup, peak memory and elapsed time, CORS (allowed and disallowed origin), and zero-cost eligibility (no payment method required, no paid add-ons). State that Gate A needs neither the full engine, nor the full Run, nor a hibernation wait.
    - Done when: every 19.2 item has a step and an empty result row.
    - Evidence: the document.
    - _Requirements: 19.1, 19.2, 19.3_

  - [x]* 1.6 Write local probe tests
    - Pytest tests calling the probe app through the FastAPI test client for pass, fail, timeout, temp-dir cleanup, and CORS rejection of an unlisted origin.
    - Depends: 1.2.
    - _Requirements: 19.2_

- [x] 2. Checkpoint — Execute Gate A [HUMAN]
  - A human deploys the probe to Render Free and the probe page to Cloudflare Pages, runs `docs/feasibility/gate-a.md`, and records measured values in `docs/feasibility/gate-a-results.md`.
  - Done when: every row has pass or fail and a measured value.
  - Closed 2026-12-04: the human recorded Gate A as PASS (all ten rows) in `docs/feasibility/gate-a-results.md`, on Backend and Frontend revision `5733f84`. Row A8 used the cgroup evidence accepted by the amended Requirement 19.5.
  - Stop: if any item fails, stop all affected implementation work and request a human deployment decision before continuing (Requirement 19.8). Engine work that does not depend on the failed item (tasks 3–11) may continue only if the human approves.
  - Ensure all tests pass, ask the user if questions arise.
  - _Requirements: 19.1, 19.2, 19.8, 19.10_

### Phase 2 — Verification Engine

- [x] 3. Implement serialization foundations and the manifest
  - [x] 3.1 Implement Canonical_JSON and publish its contract
    - Objective: one deterministic byte encoding for manifests and Reports.
    - Depends: 2.
    - Scope: `ghostproof/engine/canonical.py` encoder and strict decoder per the design (sorted keys by code point, no whitespace, minimal escaping with lowercase `\uXXXX`, integers only within ±(2^53−1), duplicate-key, lone-surrogate, and float rejection, UTF-8 without BOM); `docs/canonical-json.md` publishing number formatting, string escaping, and per-field list ordering.
    - Done when: encoding a nested value and decoding it returns an equal value; each rejection case raises an error naming the location.
    - Evidence: unit test output.
    - _Requirements: 11.1, 11.11_

  - [x] 3.2 Implement digests
    - Objective: File_Digest, Manifest_Digest, and Production_Code_Digest exactly as designed.
    - Depends: 2.
    - Scope: `ghostproof/engine/digests.py`; Production_Code_Digest over sorted `"<relpath>\n<sha256>\n"` lines.
    - Done when: digests are independent of filesystem listing order and match `hashlib` computed by hand in a test.
    - Evidence: unit test output.
    - _Requirements: 1.3, 1.8, 2.5_

  - [x] 3.3 Implement the Manifest model, parser, and printer
    - Objective: strict, round-trippable Fixture_Manifest handling.
    - Depends: 3.1.
    - Scope: `ghostproof/engine/manifest.py` dataclasses from the design; parser with `object_pairs_hook` duplicate-key rejection, required and unknown field checks at every level, type and pattern checks, duplicate-identifier checks, undeclared requirement references, `"self-referential manifest digest"`, `scenarios` keys exactly `weak`/`improved`, symbol and challenge file membership in `production_files`, exactly one Controlled_Challenge; errors carry a JSON-pointer location and reason. Printer emits manifest JSON the parser accepts. `contracts/manifest.schema.json`.
    - Done when: the design's example manifest parses, prints, and parses back to an equal object.
    - Evidence: unit test output.
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.7, 6.1_

  - [x] 3.4 Write the manifest round-trip property test
    - **Property 5: Manifest round-trip**
    - **Validates: Requirements 3.5, 3.6**
    - Hypothesis strategy builds small valid Manifest objects; assert `parse(print(m)) == m`.
    - Depends: 3.3.

  - [x]* 3.5 Write manifest strict-parsing table tests
    - **Property 6: Manifest strict parsing**
    - **Validates: Requirements 3.2, 3.3, 3.4, 3.7**
    - One parameterized case per corruption kind; assert the error names the field or location and the reason.
    - Depends: 3.3.

  - [x]* 3.6 Write Canonical_JSON and digest edge-case tests
    - Non-ASCII strings, control characters, astral characters, integer bounds, duplicate keys.
    - Depends: 3.1, 3.2.
    - _Requirements: 11.1, 11.11_

- [x] 4. Implement the Outcome_Classifier
  - [x] 4.1 Implement reconciliation, precedence, and baseline classification
    - Objective: conservative classification that can never produce a false kill.
    - Depends: 2.
    - Scope: `ghostproof/engine/classify.py` with `Outcome`, `BaselineOutcome`, `PhaseResult`, `ExecutionResult`, runner-status types; the exit-status reconciliation table; the 10-level Outcome_Precedence plus the `unrecognized_execution_state` fallback; baseline classification into `PASS`, `EMPTY_CLAIM`, `BASELINE_FAILED`, `UNSTABLE_BASELINE`, `NOT_RUN`; exclusion propagation (empty claim → `EMPTY_CLAIM`; failed or unstable baseline → `NOT_RUN` with the Baseline_Outcome as reason; baseline `NOT_RUN` → `NOT_RUN` "run deadline exceeded"), applied identically to the Controlled_Challenge; stable error codes and required reasons.
    - Done when: a pure function maps any input record set to exactly one Outcome, and the exit code alone never decides an Outcome.
    - Evidence: unit test output.
    - _Requirements: 4.5, 7.2, 7.3, 7.4, 7.7, 9.2–9.16_

  - [x] 4.2 Write classifier property tests
    - **Property 19: Conservative KILLED/SURVIVED gating** — **Validates: Requirements 9.3, 9.4, 9.9**
    - **Property 20: Outcome precedence and override** — **Validates: Requirements 9.10, 9.13, 9.14, 9.15**
    - **Property 21: Classification totality, reconciliation, and fallback** — **Validates: Requirements 9.2, 9.11, 9.12, 9.16**
    - Hypothesis generates phase-record sets, exit statuses, completion-record presence and counts, duplicates, and runner statuses. Include explicit examples for call failure plus teardown error (`TEST_ERROR`) and call failure plus skip (`INCOMPLETE_EXECUTION`).
    - Depends: 4.1.

  - [x]* 4.3 Write baseline and exclusion table tests
    - **Property 16: Baseline classification** — **Validates: Requirements 7.2, 7.3, 7.7, 4.5**
    - **Property 17: Exclusion propagation to Mutants and the Controlled_Challenge** — **Validates: Requirements 4.5, 7.4, 10.12, 15.5**
    - Depends: 4.1.

- [x] 5. Implement the Fixture_Registry and the payment-retry Fixture
  - [x] 5.1 Implement the Fixture_Registry
    - Objective: load only reviewed, bundled Fixtures and exclude anything that fails integrity.
    - Depends: 3.2, 3.3.
    - Scope: `ghostproof/engine/registry.py` with load checks 1–11 from the design (Allowed_Files membership and partition, digests, path escape, symlink escape, Symbol_Association resolution to exactly one function node, scenario names and sameness, declared versus present test files, UTF-8 without BOM or foreign coding cookie); exclusion records with Fixture_ID, path, and exact reason strings; Manifest_Digest computed at load; `reverify(fixture)` for Run start. Loads only from the package's `ghostproof/fixtures/` directory.
    - Done when: a valid temporary fixture loads; each check failure excludes it with the expected reason.
    - Evidence: unit test output.
    - _Requirements: 1.1–1.6, 1.8–1.10, 2.1–2.3, 2.6_

  - [x] 5.2 Create the synthetic payment-retry Fixture
    - Objective: the one bundled Fixture that demonstrates the method.
    - Depends: 5.1.
    - Scope: `ghostproof/fixtures/payment_retry/` with `payment/retry.py` (new synthetic code containing comparisons, `and`/`or`, `not`, and `if` predicates inside the associated symbols), `tests_weak/test_retry.py` (happy-path tests that leave the attempt-limit boundary untested), `tests_improved/test_retry.py` (adds boundary and transient-versus-permanent tests), both marked with `@pytest.mark.req(...)`; `ghostproof-fixture.json` with requirements, Symbol_Associations, CC-1 off-by-one challenge, Allowed_Files, File_Digests; `scripts/compute_fixture_digests.py` that prints digests for human review (it does not edit the manifest silently). Tests may not use `conftest.py`.
    - Done when: the registry loads exactly one Fixture, `payment_retry`, with no exclusions; both suites pass on unmodified code with plain pytest.
    - Evidence: registry load output and pytest output.
    - CC-1 (6.6, 6.7): declare a distinct predeclared Controlled_Challenge that no generated Mutant reproduces (for example a changed default constant, not a comparison, connector, or negation replacement), verified by a test that compares CC-1 bytes with every generated Mutant's bytes. The human reviews and freezes CC-1 before any Requirement 21 demonstration test is written.
    - Stop: mandatory human review of CC-1 and the fixture content before demonstration tests are written and before the Recorded_Report is committed (task 11.2).
    - Status: complete. The human approved and froze CC-1 on 2026-12-04 (`docs/fixtures/payment_retry.md`, digests pinned by a test). The Requirement 21 demonstration tests are in `tests/engine/test_demonstration.py` and assert the official runner's measured Report. The earlier throwaway preview is disclosed there as preliminary only.
    - _Requirements: 1.7, 2.1, 2.2, 6.1, 6.6, 6.7, 21.1–21.3_

  - [x]* 5.3 Write registry table tests
    - **Property 1: Allowed_Files bidirectional membership** — **Validates: Requirements 1.2, 2.6**
    - **Property 2: File_Digest verification** — **Validates: Requirements 1.3, 1.4**
    - **Property 3: Path-escaping exclusion** — **Validates: Requirements 1.9**
    - **Property 4: Scenario sameness** — **Validates: Requirements 2.2, 2.3**
    - Plus example tests for symlink escape (1.10), unsupported encoding, missing and ambiguous symbols (1.6).
    - Depends: 5.1.

- [x] 6. Implement the Mutation_Engine
  - [x] 6.1 Implement byte-preserving source handling and the three operator families
    - Objective: correct, localized mutations at UTF-8 byte offsets.
    - Depends: 3.1, 3.2.
    - Scope: `ghostproof/engine/mutation.py`: raw-byte reading, `bytes.splitlines(keepends=True)` line-start table, `ast` position conversion, operator location by scanning the gap between sibling operands (approved deviation from `tokenize`: comparison operator by index, `and`/`or` connectors between operand spans, `not` token); Comparison_Replacement with the fixed mapping and no `is`/`is not`/`in`/`not in`; per-position chained comparisons; Boolean_Connector_Replacement flipping all connectors of one `BoolOp`; Boolean_Negation for `If`, `While`, `IfExp`, and comprehension `ifs` tests plus `not` removal; single-range splice; structural AST verification with one parenthesized retry; `compile()` check flagging `INVALID_MUTANT`.
    - Done when: each family produces the expected bytes on small sample functions, including CRLF and non-ASCII lines.
    - Evidence: unit test output.
    - _Requirements: 5.1, 5.6, 5.7, 5.9, 5.11, 5.12_

  - [x] 6.2 Implement scope, ownership, ordering, Mutant_IDs, discards, and diffs
    - Objective: one deterministic, test-independent Planned_Mutant_Inventory.
    - Depends: 6.1.
    - Scope: in `mutation.py`: eligible regions (function bodies, excluding decorators, defaults, annotations), covering set, innermost owner, union of requirements; one Mutant per location and logical operation; sort key (file, start byte, end byte, operator index, family, normalized replacement); Mutant_ID `m1-<sha256(Canonical_JSON([...]))>`; uniqueness check failing with `mutant_id_collision`; discard records and counts (`no_op`, `unlocatable_operator`, `structure_mismatch`); per-Mutant `mutant_source_sha256` (SHA-256 of the exact bytes of the complete mutated file, K2) and diff record, with a test that rebuilds the file from the original bytes and the splice and compares the hash; `generate(fixture) -> Inventory` taking only Production_Code and Symbol_Associations as input.
    - Done when: generating twice for the bundled Fixture yields identical inventories and the bundled files are byte-identical afterward.
    - Evidence: unit test output plus inventory size printed for the bundled Fixture.
    - _Requirements: 5.2–5.5, 5.8, 5.10, 5.13–5.15, 2.4, 2.5_

  - [x] 6.3 Write mutation property tests
    - **Property 10: Mutation determinism and ordering** — **Validates: Requirements 5.4, 5.5**
    - **Property 11: Single localized, byte-preserving mutation** — **Validates: Requirements 5.6, 5.9**
    - **Property 14: Mutant_ID test-independence and uniqueness** — **Validates: Requirements 5.14, 5.15, 2.4**
    - Small generator of Python functions with comparisons (including chains and ineligible operators), `and`/`or` mixes, `not`, the four predicate kinds, non-ASCII identifiers and strings, random LF/CRLF/CR, comments, and parenthesized line breaks. Check Properties 9, 12, 13 in the same tests where convenient.
    - Depends: 6.2.

  - [x]* 6.4 Write the required mutation example tests
    - **Property 9: Mutation scope confinement** — **Validates: Requirements 5.2, 5.3, 5.13**
    - **Property 12: Comparison mapping exactness** — **Validates: Requirements 5.11**
    - **Property 13: No-op discard accounting** — **Validates: Requirements 5.8**
    - Explicit cases: non-ASCII before the operator, CRLF and CR, mixed eligible and ineligible chain, `x or a and b` regrouping, comments and line breaks between operands, multiline predicate, method plus nested function both associated.
    - Depends: 6.2.

- [x] 7. Checkpoint — Engine core
  - Ensure all tests pass, ask the user if questions arise.
  - Done when: `pytest` passes for tasks 3–6 and `import ghostproof.engine` still needs only pytest at runtime.

- [x] 8. Implement execution: plugin, Test_Runner, and Marker_Collector
  - [x] 8.1 Implement the in-repo pytest plugin
    - Objective: exact per-phase records without third-party plugins.
    - Depends: 7.
    - Scope: `ghostproof/engine/plugin.py` with the `--ghostproof-report` option writing JSONL `collect_error`, `inventory` (node IDs with `req` marker args and keyword names), `phase` (normalized setup, call, teardown states including xfailed and xpassed), and `complete` (exitstatus, record count) records.
    - Done when: running pytest with `-p ghostproof.engine.plugin` on a sample file writes the expected records.
    - Evidence: sample JSONL in test output.
    - _Requirements: 9.1, 4.1_

  - [x] 8.2 Implement the Test_Runner
    - Objective: bounded, isolated, repeatable Executions.
    - Depends: 8.1.
    - Scope: `ghostproof/engine/runner.py`: Disposable_Copy `work/` and `control/` layout copying only Production_Code and the selected Scenario's tests; write mutated or challenge source; pre-launch Production_Code digest gate (`"code digest mismatch"`, no launch); fixed argv with `sys.executable`, `-c` trusted ini, `--noconftest`, `--strict-markers`, `-p no:cacheprovider`, plugin, `-o addopts=`; environment allowlist; effective timeout `min(Execution_Timeout, deadline − now)`; `start_new_session` plus `killpg` SIGTERM, 2 s, SIGKILL, 5 s reap, `termination_failed`; bounded stdout and stderr reader threads (64 KiB) and record-file cap (2 MiB); `finally` cleanup with one retry and `cleanup_failures`; path normalization to `<DISPOSABLE>`, `<PYTHON>`, `<GHOSTPROOF_SRC>`; diagnostics truncated to 4 KiB; `unsupported_platform` refusal outside Linux and macOS.
    - Done when: a passing and a failing Claim run end to end and return records plus a runner status; the Disposable_Copy is removed.
    - Evidence: unit and integration test output.
    - _Requirements: 8.1–8.10, 11.9_

  - [x] 8.3 Implement the Marker_Collector
    - Objective: Claims taken from the tests themselves.
    - Depends: 8.2.
    - Scope: `ghostproof/engine/markers.py`: `--collect-only` over the Scenario's sorted test files in a Disposable_Copy; build Claims from `inventory` records, sorted node IDs, duplicate identifiers on one item counted once; Run failures `"undeclared requirement marker"`, `"malformed requirement marker"`, `"baseline collection error"`, `collection_timeout`, `collection_infrastructure_error`; exit 5 yields empty Claims.
    - Done when: collecting the bundled Fixture gives non-empty, sorted Claims for each Scenario.
    - Evidence: printed Claims for both Scenarios.
    - _Requirements: 4.1–4.4, 4.6, 4.7_

  - [x] 8.4 Write real-subprocess reconciliation integration tests
    - Against the pinned pytest: pass, call failure, setup error, teardown error, skip in setup and in call, xfail, xpass, collection error in an imported module, a nonexistent Claim node ID, no tests collected, `pytest.exit`, `os._exit`. Each case must hit the reconciliation row and Outcome the design specifies; no abnormal case may give `KILLED` or `SURVIVED`.
    - Depends: 8.2.
    - _Requirements: 9.1, 9.2, 9.5–9.9, 9.12_

  - [x]* 8.5 Write runner isolation, timeout, and cleanup tests
    - **Property 18: Pre-launch digest gate** — **Validates: Requirements 8.5, 8.6**
    - Timeout kills a test that spawns a sleeping child; output caps; cleanup failure recorded without changing Outcomes; a stray `conftest.py` or `pytest.ini` has no effect; environment is exactly the allowlist.
    - Depends: 8.2.
    - _Requirements: 8.3, 8.4, 8.7, 8.8, 8.9_

  - [x]* 8.6 Write marker collection tests
    - **Property 7: Claim node IDs are ordered** — **Validates: Requirements 4.2**
    - **Property 8: Malformed or undeclared markers fail the Run** — **Validates: Requirements 4.3, 4.4**
    - Depends: 8.3.

- [x] 9. Implement evidence, the Report, and Run orchestration
  - [x] 9.1 Implement evidence aggregation
    - Objective: per-requirement results, summaries, and comparisons in the Evidence_Payload.
    - Depends: 7.
    - Scope: `ghostproof/engine/evidence.py`: results keyed `scenarios.<s>.requirements.<r>.mutant_results.<mutant_id>` and `challenge_results.<challenge_id>`; summary with all 11 Outcome counts, `planned_mutants`, adequacy `{killed, conclusive}` or `"N/A"`, `incomplete_analysis`; Controlled_Challenge excluded from counts and adequacy; `comparisons` lists (weak survived / improved killed, weak killed / improved survived, improved survived); fixed labels and Limitations_Statement text; Comparable_Inputs assembly; Evidence_Payload versus Run_Metadata split.
    - Done when: aggregation over a synthetic result set yields the expected summary and comparisons.
    - Evidence: unit test output.
    - _Requirements: 5.10, 6.3, 6.4, 7.5, 7.6, 10.1–10.12, 11.2, 11.8, 11.10_

  - [x] 9.2 Implement the Report model and Report_Serializer
    - Objective: canonical, hash-verified, invariant-checked Reports.
    - Depends: 9.1.
    - Scope: `ghostproof/engine/report.py`: dataclasses from the design; serialize to Canonical_JSON; Evidence_Hash outside the payload; strict parse (unknown and missing fields at every level, duplicate keys, `evidence_hash_mismatch`, all accounting invariants) with field-path errors; 5 MiB `report_too_large` cap; `contracts/report.schema.json` using `mutant_source_sha256` and `controlled_challenges[].source_sha256`, both defined as the SHA-256 of the exact bytes of the complete mutated or modified file (K2).
    - Done when: a synthetic Report serializes, parses, and serializes byte-identically; an edited payload is rejected.
    - Evidence: unit test output.
    - _Requirements: 11.1–11.6, 11.8_

  - [x] 9.3 Write aggregation and Report property tests
    - **Property 22: Adequacy_Ratio definition** — **Validates: Requirements 10.1, 10.2**
    - **Property 23: Outcome-count invariant** — **Validates: Requirements 10.4, 10.5, 6.4**
    - **Property 24: Report round-trip** — **Validates: Requirements 11.1, 11.6**
    - Depends: 9.2.

  - [x]* 9.4 Write Report strict-parsing, challenge-exclusion, and normalization table tests
    - **Property 15: Controlled_Challenge exclusion** — **Validates: Requirements 6.3, 6.4**
    - **Property 25: Report strict parsing and hash verification** — **Validates: Requirements 11.3, 11.5**
    - **Property 27: Evidence normalization** — **Validates: Requirements 11.9, 8.10**
    - Depends: 9.2.

  - [x] 9.5 Implement Run orchestration
    - Objective: the single engine entry point shared by the CLI and Backend.
    - Depends: 8.3, 9.2, 5.2, 6.2, 4.1.
    - Scope: `ghostproof/engine/run.py` `run_fixture(fixture_id, *, environment_label, evidence_source, progress_callback=None) -> Report`: platform check, deadline, registry re-verification, Claim collection, one shared inventory, two baseline samples per non-empty Claim before any Mutant, Mutant and Controlled_Challenge execution (challenge `find` exactly once, else `challenge_apply_failed`), classification, aggregation, serialization; deadline exhaustion records remaining items `NOT_RUN` "run deadline exceeded" and returns a `failed` Report; returns only after every subprocess is reaped. `progress_callback(finished, planned)` supports status counts.
    - Done when: `run_fixture("payment_retry", ...)` returns a parseable Report locally.
    - Evidence: Report file and its summary printed.
    - _Requirements: 1.4, 2.4, 6.2, 6.5, 7.1, 7.8, 12.4, 15.4, 15.5_

  - [x]* 9.6 Write orchestration tests with a fake runner
    - Baseline blocked pairs keep the full inventory as `NOT_RUN`; empty Claims yield `EMPTY_CLAIM`; deadline exhaustion mid-Run; challenge apply failure; progress counts reach planned.
    - Depends: 9.5.
    - _Requirements: 4.5, 7.4, 10.12, 15.5, 6.5_

- [x] 10. Implement the CLI
  - [x] 10.1 Implement `ghostproof run` and `ghostproof compare`
    - Objective: local reproduction through the same engine path as the Backend.
    - Depends: 9.5.
    - Scope: `ghostproof/cli/__init__.py` and a console script: `run <fixture_id> --out <path> [--environment-label local|ci]` (the label is the only extra flag and does not affect execution; it is recorded in Run_Metadata only); unknown Fixture_ID → exit 2 and the list of valid IDs; `compare <a> <b>` → `identical`, `different`, or `not comparable` with differing field paths, ignoring Run_Metadata; parse failure → exit 2. Exit codes as designed. No fixture, source, test path, or execution parameter is accepted.
    - Done when: `ghostproof run payment_retry --out /tmp/r.json` writes a Report and `compare` of a Report with itself prints `identical`.
    - Evidence: CLI output.
    - _Requirements: 12.1–12.6, 13.4_

  - [x]* 10.2 Write CLI tests
    - Unknown Fixture_ID, `different`, `not comparable`, metadata-only differences compare `identical`, edited payload rejected with exit 2.
    - Depends: 10.1.
    - _Requirements: 12.2, 12.3, 13.3, 13.6_

- [x] 11. Run the real weak-versus-improved experiment
  - [x] 11.1 Add the reproducibility test and recorded-report script
    - **Property 26: Evidence_Hash reproducibility of the bundled Fixture**
    - **Validates: Requirements 11.7**
    - Depends: 10.1.
    - Scope: `tests/test_reproducibility.py` runs the bundled Fixture twice through the CLI and asserts `compare` prints `identical` when the reproducibility preconditions hold. `scripts/record_reference_report.py` runs the CLI, sets Evidence_Source `recorded` and the evaluated source revision, and writes `evidence/recorded/payment_retry.json` plus a copy for the Frontend bundle path `frontend/src/recorded/payment_retry.json`, and generates the Fixture_Snapshot `evidence/recorded/payment_retry.snapshot.json` with a copy at `frontend/src/recorded/payment_retry.snapshot.json` (K1; exact source text and line endings, digests equal to the Report's Comparable_Inputs). A test asserts the snapshot matches the bundled Fixture bytes.
    - Done when: two local Runs compare `identical`; the recorded file parses.
    - Evidence: compare output, Report summary (Baseline_Outcomes, per-requirement counts, the comparison lists, CC-1 outcomes), and the measured local duration.
    - _Requirements: 11.7, 11.10, 18.1, 18.12, 18.13_

  - [x] 11.2 Checkpoint — Human review of the experiment [HUMAN]
    - A human reviews the fixture and the measured Report against Requirement 21: baseline `PASS` for every non-empty Claim; at least one generated Mutant `SURVIVED` in `weak` and `KILLED` in `improved`; CC-1 `SURVIVED` in `weak` and `KILLED` in `improved`.
    - Stop: if a target is missed, revise the Fixture through human review and rerun. Never alter a measured Report.
    - Done when: the human approves and the Recorded_Report is committed.
    - Closed 2026-12-04: the human approved the fixture and the measured Report (revision `4e59e35`). The Recorded_Report and Fixture_Snapshot are committed under `evidence/recorded/` with pinned digests (`docs/fixtures/payment_retry.md`). CC-1 is disclosed as not a blind experiment.
    - Ensure all tests pass, ask the user if questions arise.
    - _Requirements: 21.1, 21.2, 21.3_

### Phase 3 — Backend API

- [x] 12. Implement the Backend
  - [x] 12.1 Implement the Run_Controller
    - Objective: atomic single-Run admission and bounded retention.
    - Depends: 11.2.
    - Scope: `RunController` class in `ghostproof/backend/app.py`: `threading.Lock` compare-and-set on `active_run`; one background worker thread calling `run_fixture` with `evidence_source="live"`; progress counts; slot cleared in `finally` after the engine returns; held slot after `termination_failed` until a reaper sees the child exit; no queue; keep at most five terminal live Reports within the 25 MiB budget, oldest evicted first, active Run never evicted; memory-only state.
    - Done when: a direct Python test admits one Run, rejects a second while active, and evicts the oldest at the sixth terminal Report.
    - Evidence: unit test output.
    - _Requirements: 15.1–15.3, 15.5, 15.8, 15.10–15.12_

  - [x] 12.2 Implement the six API endpoints
    - Objective: the approved, minimal JSON API.
    - Depends: 12.1.
    - Scope: in `ghostproof/backend/app.py`: the six routes from the design; Pydantic request model with `extra="forbid"` and the Fixture_ID pattern (422); Run id UUIDv4 path pattern (422); 404 for unknown Fixture or Run, or a discarded Report; 409 `busy` with the active Run id; status `{status, finished_executions, planned_executions, reason?}`; Report download as `application/json` Canonical_JSON with a `Content-Disposition` attachment header; `{error_code, message}` for every error including validation and 500; CORS from an allowed-origins environment variable; `docs_url`, `redoc_url`, `openapi_url` set to `None`; health returns version and Evaluated_Source_Revision from an environment variable or build file; startup removes stale `gp-*` temp directories; `render.yaml` start command switched from the probe to this app with one worker. `GET /fixtures/{id}` returns source text byte-exact (K3); tests cover Unicode, CRLF, LF, and files with and without a trailing newline, and verify exact bytes after decoding the API representation.
    - Done when: the FastAPI test client completes a full Run of `payment_retry` and downloads its Report, and the byte-exact fixture tests pass.
    - Evidence: test client output.
    - _Requirements: 14.1–14.5, 15.4, 15.6, 15.7, 15.13, 16.1–16.6, 16.8, 16.9, 20.3, 20.4_

  - [x] 12.3 Export and commit the OpenAPI document
    - Depends: 12.2.
    - Scope: `scripts/export_openapi.py` builds the app with the schema enabled and writes `contracts/openapi.json`; a test fails if the committed file is stale.
    - Done when: the committed file matches the generated one.
    - _Requirements: 16.7_

  - [x] 12.4 Write admission and retention concurrency tests
    - **Property 28: Atomic single-run admission** — **Validates: Requirements 15.9, 15.1, 15.2**
    - **Property 29: Terminal-report retention bound** — **Validates: Requirements 15.10, 15.11, 15.12**
    - Barrier-released threads post concurrently to the Run_Controller and through the test client with a stubbed engine; exactly one 202, the rest 409 with the active Run id. Sequence tests cover eviction, slot release after return, and the held slot after `termination_failed`.
    - Depends: 12.2.

  - [x]* 12.5 Write API integration tests
    - One to three cases per endpoint: 404 unknown Fixture and Run, 422 extra field, bad Fixture_ID and bad Run id, error body shape, CORS allowed versus disallowed origin, `/docs` and `/openapi.json` not served, failed-Run reason.
    - Depends: 12.2.
    - _Requirements: 14.2, 14.3, 15.7, 15.13, 16.1, 16.6–16.9_

- [x] 13. Checkpoint — Backend complete
  - Ensure all tests pass, ask the user if questions arise.
  - Done when: engine, CLI, and Backend tests pass and the Engine still imports without FastAPI.

### Phase 4 — Dedicated UI/UX Design Approval

- [x] 14. Checkpoint — UI/UX design approval [HUMAN]
  - Stop for the human-led visual design. The product design "Counterfactual Workbench" (Night Bench theme) is frozen in outline in `docs/ui-design.md`. Visual tokens, typography, colors, animation, and detailed layouts are decided by the human here and recorded in `docs/ui-design.md`, including tool-measured contrast ratios.
  - Done when: the human approves the visual design for the Verification Lab, Evidence Inspector, and Experiment Report views, and `docs/ui-design.md` records the frozen design with tool-measured contrast values.
  - Closed 2026-12-04: the human approved and froze the Counterfactual Workbench (Night Bench). `docs/ui-design.md` records it, with contrast measured by `wcag-contrast` and in a rendered Chrome check. `bone-2` had no value in the brief and is mapped to the secondary tone `#A8A196` (flagged for confirmation).
  - Stop: Frontend implementation (task 15) does not start before this approval. If approval misses cutoff C4, the human may approve the neutral fallback described in the schedule.
  - Ensure all tests pass, ask the user if questions arise.

### Phase 5 — Frontend Implementation

Implemented as the Counterfactual Workbench (`frontend/src/components/`, `frontend/src/model/`). The Verification Lab, Evidence Inspector and Experiment Report views are regions of one workspace rather than three pages. The fixture list is a selector and fixture detail is the Repository Explorer. Optional component tests (15.7) are not done. The browser scripts in `frontend/scripts/browser-checks/` are the component-level evidence. The optional features (Ghost Replay, Evidence Chain, Detection Matrix, test-file differences) are not implemented.

Note: earlier work on the Frontend report model and accessible tables after task 11.2 is approved in principle only. It requires the actual report contract, the measured Recorded_Report, and separate human authorization. No Frontend component is implemented before that.

- [x] 15. Implement the Frontend
  - [x] 15.1 Implement Report contract types and the validator
    - Objective: never display an unvalidated or altered Report.
    - Depends: 14.
    - Scope: `frontend/src/report/` TypeScript types from `contracts/report.schema.json`; strict structural validation (required and unknown fields), schema major version check, Canonical_JSON re-encoding plus SHA-256 via Web Crypto to verify the Evidence_Hash, and the accounting invariants; returns either a validated Report or a read failure. Also imports the Report and the Fixture_Snapshot as raw text with strict UTF-8 decoding, and validates the snapshot (K1, 18.12 to 18.14): same Fixture_ID and Evaluated_Source_Revision, recomputed manifest, file and production-code digests equal to the Report's Comparable_Inputs, safe relative paths, no duplicate keys, no unexpected or missing files. A failed snapshot withholds fixture context only and never rejects a valid Report.
    - Done when: the committed Recorded_Report validates; a copy with an edited payload fails.
    - Evidence: unit test output.
    - Authorized early by the human after Task 11.2 (before Task 14), limited to the data layer and unstyled accessible tables. Cross-language tests: `npm test`; bundled evidence check: `npm run verify:evidence`.
    - _Requirements: 17.10, 17.11_

  - [x] 15.2 Implement the API client and availability state machine
    - Objective: correct states whether the Backend is live, asleep, busy, or down.
    - Depends: 14.
    - Scope: `frontend/src/api/` client using `VITE_API_BASE_URL`; health request at load with backend-starting state up to 90 s, then backend-unavailable with retry; Run start sending only `{fixture_id}`; busy state on 409 with retry; polling every 2 s (within 1–5 s) while `running`, showing finished and planned counts; timeout state for "run deadline exceeded"; HTTP 4xx/5xx shows status and message; `LiveRegion` announcing loading, status, and error changes.
    - Done when: the state machine has a reducer covering every state in the design diagram.
    - Evidence: unit test output for the reducer.
    - _Requirements: 17.2, 17.3, 17.13, 18.5–18.9, 18.11_

  - [x] 15.3 Implement the Verification Lab view
    - Depends: 15.2.
    - Scope: consumes only verified fixture context (K1). `FixtureList`, `FixtureDetail` (requirements, Symbol_Associations, challenge description, Production_Code and both Scenarios' test sources), `RunController` start and progress.
    - Done when: a Visitor can pick the Fixture and start a Run with keyboard only.
    - _Requirements: 17.1, 17.2, 17.3, 17.12_

  - [x] 15.4 Implement the Experiment Report and Evidence Inspector views
    - Depends: 15.1.
    - Scope: `ReportView` per requirement and Scenario (Claim node IDs, Baseline_Outcome, Adequacy_Ratio or `N/A`, raw counts, exclusion reasons, Incomplete_Analysis marker); incomplete-result state naming each affected pair; `ScenarioComparison` with the 10.7 and 10.8 lists; `MutantDetail` with Mutant_ID, family, original versus mutated lines as a diff, requirements, per-Scenario Outcome and Phase_Results; `ControlledChallengePanel` labeled "predeclared controlled challenge"; `ProvenanceAndLimitations` with Release_Provenance, Comparable_Inputs, and the Limitations_Statement. Outcomes shown as text, not color alone.
    - Done when: the Recorded_Report renders every section.
    - _Requirements: 17.4–17.8, 17.12, 18.10_

  - [x] 15.5 Implement recorded evidence, the evidence-source badge, and download
    - Depends: 15.3, 15.4.
    - Scope: consumes only verified Fixture_Snapshot context (K1). Bundle `frontend/src/recorded/payment_retry.json` statically and render it with no Backend request; `EvidenceSourceBadge` shows "Recorded evidence" with `finished_at`, environment label, and revision, or "Live run" with Run id and start time; a recorded Report is shown only if its Evidence_Source is `recorded` and is never shown as a new Run; `DownloadReportButton` downloads the exact Canonical_JSON bytes; wire views into `App`.
    - Done when: with the Backend unreachable, the Recorded_Report is fully viewable and downloadable.
    - _Requirements: 17.9, 18.1–18.4, 18.6, 18.7, 19.10_

  - [x] 15.6 Apply the approved visual design, accessibility, and responsive behavior
    - Depends: 15.5.
    - Scope: implement only what `docs/ui-design.md` approved; visible focus indicators; contrast at least 4.5:1 normal and 3:1 large text; keyboard operation of every control; responsive layout for narrow and wide screens.
    - Done when: a keyboard-only pass reaches every control, and the palette's measured contrast ratios are listed in `docs/ui-design.md`.
    - _Requirements: 17.12, 17.14, 17.15_

  - [ ]* 15.7 Write Frontend component tests
    - Vitest with Testing Library (run with `vitest --run`): each availability state, recorded versus live badge, read-failure message with no partial results on a hash mismatch, busy and timeout states, HTTP error display, live-region announcements.
    - Depends: 15.6.
    - _Requirements: 17.10, 17.11, 17.13, 18.2–18.11_

- [x] 16. Checkpoint — Frontend complete
  - Ensure all tests pass, ask the user if questions arise.
  - Done when: `npm run build` and the Frontend tests pass and the build reads the Backend URL from build configuration.

### Phase 6 — Deployment Feasibility Gate B

- [ ] 17. Execute Gate B and finalize limits
  - [x] 17.1 Write the Gate B procedure and measurement script
    - Depends: 16.
    - Scope: `docs/feasibility/gate-b.md` with steps and a results table for every item in Requirements 19.5–19.7; `scripts/gate_b.py` that, against a given hosted base URL, checks health and release compatibility (version and schema major), starts the reference Run, sends a concurrent POST and expects 409, polls to completion while recording duration, downloads the Report, records its size, and runs `ghostproof compare` against a local CLI Report. Aggregate memory is taken from the Render metrics view plus process-level `getrusage` values, as documented in the procedure.
    - Done when: the script runs against a locally started Backend and produces a results file.
    - Evidence: local dry-run results.
    - _Requirements: 19.4, 19.5, 19.6, 19.7_

  - [x] 17.2 Checkpoint — Execute Gate B [HUMAN]
    - A human deploys the Backend to Render Free and the Frontend to Cloudflare Pages, runs `docs/feasibility/gate-b.md`, and records results in `docs/feasibility/gate-b-results.md`: reference Run duration versus the 60 s target, aggregate peak memory versus 450 MB, Report size, 409 rejection, release compatibility, hosted-versus-CLI `identical`, cold start and recovery after hibernation (or the reason it could not be measured), and Frontend reachability while the Backend sleeps. Results are labeled as measurements of one deployment, not benchmarks.
    - Stop: if any item fails, stop the affected work and request a human deployment decision.
    - Status 2026-12-04: automated hosted measurements are recorded in `docs/feasibility/gate-b-results.md` (revision `36a5c8b`). The owner accepted the 61.41 s, 66.93 s and 66 s runs as design-target deviations. A decision proposal is in `docs/feasibility/gate-b-decision-proposal.md`. Cold start, recovery, Frontend-while-asleep, the browser live run and the zero-cost re-check are pending: `docs/feasibility/gate-b-manual-runbook.md`. Decision recorded by the owner on 2026-12-04: PASS with documented exceptions (Option A). Cold start and recovery are NOT MEASURED with the Requirement 19.6 reason recorded, and reachability while the Backend is in confirmed hibernation (19.10) is unobserved and accepted by the owner. The zero-cost re-check was confirmed by the owner.
    - Ensure all tests pass, ask the user if questions arise.
    - _Requirements: 19.4–19.8, 19.10_

  - [x] 17.3 Record the validated limits
    - Depends: 17.2.
    - Scope: after human approval of the measured values, write Execution_Timeout, Run_Deadline (bounded maximum from measurement), health wait, memory limit, and retention budget into `ghostproof/engine/config.py` defaults and `docs/limits.md`, each with its source measurement. Update the Frontend health wait constant to match.
    - Done when: defaults match the approved values and tests still pass.
    - Stop: do not change any default without the human's approval of the measured values.
    - Done 2026-12-04 by owner decision: no default changed. `docs/limits.md` records every value in use with its evidence. The health wait (90 s) and the retention budget (25 MiB, from the design) have no measurement and are not claimed as validated. No code change, so the measured Backend revision `36a5c8b` and Frontend `de60313` stay as deployed.
    - _Requirements: 19.9_

### Phase 7 — Quality Assurance and Release

- [ ] 18. Complete CI, documentation, Kiro artifacts, and QA
  - [x] 18.1 Add the GitHub Actions CI workflow
    - Depends: 17.3.
    - Scope: `.github/workflows/ci.yml` on push: Python 3.12, install from the lock file, run the test suite, run `ghostproof run payment_retry --environment-label ci`, run `ghostproof compare` against `evidence/recorded/payment_retry.json` (the comparison runs even if the Recorded_Report contains `TIMEOUT`; such a report is outside the 11.7 claim), regenerate the Fixture_Snapshot and fail when the committed snapshot differs (staleness check, K1), fail and print the result and differing paths on `different` or `not comparable`, upload the produced Report as an artifact; a Frontend job running `npm ci`, the tests, and the build.
    - Done when: the workflow passes on a push to the human-created public repository.
    - Evidence: workflow run link recorded in `docs/verification-matrix.md`.
    - First green run (commit `6235e78`, Linux, Python 3.12.x, Node 24): https://github.com/ankitks1209/ghostproof/actions/runs/47352129591. Both jobs passed, including the reference Run compared `identical` to the macOS-recorded report. The link is not yet in `docs/verification-matrix.md` (task 18.5).
    - _Requirements: 13.1–13.4, 13.6, 13.7_

  - [x] 18.2 Write the README and project documentation
    - Depends: 17.3.
    - Scope: `README.md` (purpose, "Trust evidence, not green checkmarks.", quick start with `.venv`, CLI usage, public URL, the Limitations_Statement, measured Gate values with their single-deployment caveat, MIT license); `docs/threat-model.md` (trusted computing base, isolation for repeatability and not secure sandboxing, out-of-scope threats, CORS is not authorization); statements that integrity checks and the Evidence_Hash detect change without proving authenticity, that checksums and CI give change detection and not tamper-proof security, that flaky or timing-dependent Executions are not guaranteed identical, and that WCAG 2.2 AA is a target and not a certification.
    - Done when: each listed statement appears and links to the relevant document.
    - Done 2026-12-04, authorized to proceed before Gate B (the `Depends: 17.3` link was waived by the human). `README.md`, `docs/limitations.md`, `docs/threat-model.md`, `docs/reproducibility.md`. The README states that Gate B is not yet recorded and keeps the human-reported run at `0c2b723` apart as historical (`docs/feasibility/gate-b-historical-observations-0c2b723.md`). The README's measured-values section must be updated by the human after Gate B.
    - _Requirements: 1.11, 11.11, 11.12, 11.13, 13.5, 14.6–14.9, 17.16_

  - [x] 18.3 Add project-specific steering
    - Depends: 17.3.
    - Scope: `.kiro/steering/` files covering the product boundaries and non-goals, engine independence and the shared engine path, the evidence wording rules (no correctness or authenticity claims, no line coverage, "requirement-associated"), and the testing approach. The root `.kiro/` directory with specs and steering is committed.
    - Done when: the steering files exist and contain no personal or Codex configuration.
    - Done: `.kiro/steering/product-boundaries.md`, `engine-independence.md`, `evidence-wording.md`, `testing-approach.md`.
    - _Requirements: 12.4, 12.5_

  - [x] 18.4 Create the bounded verification hook definition (not activated)
    - Depends: 17.3.
    - Scope: write `docs/kiro-hook-proposal.md` with one hook definition: on save of files under `ghostproof/engine/` or `ghostproof/fixtures/`, run the fast engine unit and property tests (`.venv/bin/python -m pytest tests/engine -q -x`) with a 120 s timeout. Do not create or enable the hook in `.kiro/hooks/`; a human activates it after review.
    - Done when: the proposal states the trigger, command, timeout, and why it is bounded.
    - Done: `docs/kiro-hook-proposal.md`. No file exists in `.kiro/hooks/`. The command measured 38 s locally for 379 tests.
    - Stop: activation requires human approval.

  - [x] 18.5 Build the requirements verification matrix
    - Depends: 18.1, 18.2.
    - Scope: `docs/verification-matrix.md` mapping every acceptance criterion of Requirements 1–21 to its test, document, Gate result, or CI evidence, with status. List any unverified criterion explicitly instead of marking it done.
    - Done when: all 21 requirements are listed with evidence or an explicit gap.
    - Done: `docs/verification-matrix.md` is generated by `scripts/build_verification_matrix.py` and checked by `tests/test_verification_matrix.py` and CI. It lists all 207 criteria. 16 are Partial and 5 are Pending (Gate B), each with the missing piece named. The human updates the Pending entries after Gate B.

  - [ ]* 18.6 Run optional independent QA with Kiro Crew
    - Only if time remains before cutoff C7. Review against `docs/verification-matrix.md` and record findings. Never delays mandatory deliverables.

- [x] 19. Final checkpoint — Release and submission [HUMAN]
  - A human creates and pushes the public GitHub repository (MIT, `.kiro/` committed, Recorded_Report committed), confirms CI passes, verifies the public Frontend URL with the Backend awake and asleep, records the demonstration video under three minutes, and submits to Devpost before Dec 4, 2026, 10:00 PM IST.
  - Done when: the repository URL, public application URL, CI run link, and video link are recorded in `README.md`.
  - Done 2026-12-04: `README.md` now records the repository, the public application, the CI run for `4acd6e2` (https://github.com/ankitks1209/ghostproof/actions/runs/47422696862), the video (https://youtu.be/zJtd5dulldg) and the Devpost project (https://devpost.com/software/ghostproof-trust-beyond-tests). Submitted by the owner. Note: the Frontend with the Backend asleep was not verified (Requirement 19.10); the owner accepted that limitation in the Gate B decision, so it is not claimed as verified. The Gate B record is `docs/feasibility/gate-b-results.md`.
  - Ensure all tests pass, ask the user if questions arise.
  - _Requirements: 13.1, 18.1, 19.10_

## Notes

- K4 to K6 are deferred. No expanded duration schema or deferred diagnostic feature is built. The Frontend may show `started_at`, `finished_at`, and an elapsed time labelled "between recorded timestamps" only when taken from measured metadata.

- Tasks marked with `*` are optional and are the first things cut at each schedule cutoff. Priority tests are deliberately not marked optional.
- Each task references requirement IDs for traceability; correctness properties come from the design's Correctness Properties section.
- Hypothesis is development-only; no iteration counts are mandated. Each property test carries the comment `Feature: ghostproof-mvp, Property {number}: {property_text}`.
- [HUMAN] tasks cover deployment, account eligibility, approvals, the video, and submission. A coding agent prepares their scripts and documents but does not perform them.
- Gate A or Gate B failure stops the affected work until a human makes a deployment decision.
- If ahead of schedule, task 18.1 may start right after task 11.2, because it depends only on the CLI and the Recorded_Report.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2", "1.3", "1.4", "1.5"] },
    { "id": 2, "tasks": ["1.6"] },
    { "id": 3, "tasks": ["2"] },
    { "id": 4, "tasks": ["3.1", "3.2", "4.1"] },
    { "id": 5, "tasks": ["3.3", "4.2", "6.1"] },
    { "id": 6, "tasks": ["3.4", "3.5", "3.6", "4.3", "6.2"] },
    { "id": 7, "tasks": ["5.1", "6.3", "6.4"] },
    { "id": 8, "tasks": ["5.2"] },
    { "id": 9, "tasks": ["5.3"] },
    { "id": 10, "tasks": ["7"] },
    { "id": 11, "tasks": ["8.1", "9.1"] },
    { "id": 12, "tasks": ["8.2", "9.2"] },
    { "id": 13, "tasks": ["8.3", "9.3", "9.4"] },
    { "id": 14, "tasks": ["8.4", "8.5", "8.6", "9.5"] },
    { "id": 15, "tasks": ["9.6", "10.1"] },
    { "id": 16, "tasks": ["10.2", "11.1"] },
    { "id": 17, "tasks": ["11.2"] },
    { "id": 18, "tasks": ["12.1"] },
    { "id": 19, "tasks": ["12.2"] },
    { "id": 20, "tasks": ["12.3", "12.4", "12.5"] },
    { "id": 21, "tasks": ["13"] },
    { "id": 22, "tasks": ["14"] },
    { "id": 23, "tasks": ["15.1", "15.2"] },
    { "id": 24, "tasks": ["15.3", "15.4"] },
    { "id": 25, "tasks": ["15.5"] },
    { "id": 26, "tasks": ["15.6"] },
    { "id": 27, "tasks": ["15.7"] },
    { "id": 28, "tasks": ["16"] },
    { "id": 29, "tasks": ["17.1"] },
    { "id": 30, "tasks": ["17.2"] },
    { "id": 31, "tasks": ["17.3"] },
    { "id": 32, "tasks": ["18.1", "18.2", "18.3", "18.4", "18.6"] },
    { "id": 33, "tasks": ["18.5"] },
    { "id": 34, "tasks": ["19"] }
  ]
}
```
