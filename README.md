# gh○stpr●●f GhostProof

**Would your tests notice?**  
**Trust evidence, not green checkmarks.**

GhostProof is a verification workbench for AI-generated and human-written tests. It makes small, mechanical changes to code (comparison, boolean and negation mutations), runs the tests that claim to cover each requirement, and records which changes the tests notice and which slip through. The result is a canonical, hash-verified JSON report that anyone can re-run and compare.

It is a hackathon MVP built on one small synthetic payment-retry module with a weak and an improved test suite. It shows a method. It does not certify real software.

- Public application: https://ghostproof.pages.dev (recorded evidence works with no backend)
- Backend (free tier, sleeps when idle, first request can take about a minute): https://ghostproof-backend-rhmi.onrender.com
- Repository: https://github.com/ankitks1209/ghostproof
- Demo video: https://youtu.be/zJtd5dulldg
- Devpost submission (Kiroween 2026): https://devpost.com/software/ghostproof-trust-beyond-tests
- CI (green on the final release commit `4acd6e2`): https://github.com/ankitks1209/ghostproof/actions/runs/47422696862
- License: MIT (`LICENSE`). Font notices: `THIRD_PARTY_NOTICES.md`.

## What the reference experiment shows

The bundled Fixture has two requirements. PAY-001: only transient failures are retried. PAY-003: a payment is attempted at most 3 times in total. Both suites pass on the unmodified code. GhostProof generated 6 mutants (none discarded) and one predeclared controlled challenge, CC-1 (the default attempt limit raised from 3 to 4).

| Suite | Requirement | Mutants killed | Survived | CC-1 |
|---|---|---|---|---|
| weak | PAY-001 | 2 of 4 | 2 | n/a |
| weak | PAY-003 | 1 of 2 | 1 | SURVIVED |
| improved | PAY-001 | 4 of 4 | 0 | n/a |
| improved | PAY-003 | 2 of 2 | 0 | KILLED |

Three mutants survive the weak suite and are killed by the improved one. For example, `attempt >= self.max_attempts` changed to `attempt > self.max_attempts` is not noticed by tests that never try the third attempt. These are measured results of one experiment. CC-1 was **not** a blind experiment: the generated mutants and CC-1 were tried once with a throwaway script before CC-1 was frozen (`docs/fixtures/payment_retry.md`). The committed report comes only from the official runner, with nothing tuned or removed.

Recorded evidence hash: `31c51b18b3f4172d98e1a1aed332df079a9b56c4276609a756e42c5077cd1ecb`.

## Quick start

Requires Python 3.12 (Linux or macOS) and, for the Frontend, Node 24.

```bash
git clone https://github.com/ankitks1209/ghostproof.git
cd ghostproof
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements/dev.txt
.venv/bin/python -m pip install --no-deps -e .
```

Everything below uses the project-local `.venv` and `node_modules`. Nothing is installed globally.

### CLI

```bash
.venv/bin/python -m ghostproof.cli run payment_retry --out my-report.json      # run the reference experiment
.venv/bin/python -m ghostproof.cli compare evidence/recorded/payment_retry.json my-report.json
```

`run` accepts only a bundled Fixture ID, an output path and `--environment-label local|ci`. `compare` prints `identical`, `different` or `not comparable` and every differing field path (exit codes 0, 1, 2). After `pip install`, the `ghostproof` command does the same.

### Reproduce the result

See `docs/reproducibility.md`. In short: run the command above and `compare` it with the recorded report. It should print `identical`. CI does this on Linux for every push.

### Tests

```bash
.venv/bin/python -m pytest -q                    # engine, Backend, probe (532 tests, properties with Hypothesis)
cd frontend && npm ci && npm run lint && npm test && npm run build && npm run verify:evidence
```

### Backend (local)

```bash
GHOSTPROOF_ALLOWED_ORIGINS=http://localhost:5173 .venv/bin/python -m uvicorn ghostproof.backend.app:app
```

Six operations under `/api/v1`: `GET health`, `GET fixtures`, `GET fixtures/{id}`, `POST runs` (body `{"fixture_id": "payment_retry"}` and nothing else), `GET runs/{id}`, `GET runs/{id}/report`. One Run at a time; a second request gets 409 `busy`. The contract is `contracts/openapi.json`. Deployment settings are in `render.yaml` and `deploy/`.

### Frontend (local)

```bash
cd frontend && npm ci
VITE_API_BASE_URL=http://127.0.0.1:8000 npm run dev      # omit the variable to use recorded evidence only
```

## How it works

1. **Load only reviewed code.** The Fixture registry checks every file against an allowlist and SHA-256 digests, and rejects path escapes and outside symlinks.
2. **Read claims from the tests.** `@pytest.mark.req("PAY-003")` markers decide which tests claim which requirement.
3. **Baseline first.** Each claim runs twice on unmodified code. A failing or unstable baseline blocks that pair, and its mutants are kept as NOT_RUN with the reason.
4. **Mutate.** Three operator families change one operation at a time at exact byte ranges, in a deterministic order, with stable mutant IDs.
5. **Execute with bounds.** Each execution is a separate pytest subprocess in a disposable copy with a fixed command line, a short environment allowlist, a timeout and process-group termination.
6. **Classify conservatively.** From per-phase results, never from the exit code alone. A crash, skip, setup error or timeout is never counted as a kill. Eleven exact outcome codes are kept.
7. **Report.** Canonical JSON with an Evidence_Hash over the measured payload. Volatile data (run id, timestamps, revision) sits in an unhashed `run_metadata` section.

Design, requirements and the task plan are in `.kiro/specs/ghostproof-mvp/`. The requirement-by-requirement evidence is in `docs/verification-matrix.md`. The Report format is `docs/report-contract.md` and `docs/canonical-json.md`.

## Measured values (single deployments, not benchmarks)

**Gate A** (hosted smoke test, passed by the project owner on 2026-12-04, revision `5733f84`; `docs/feasibility/gate-a-results.md`): Python 3.12.16 on Linux 6.8; pass, fail and timeout probes completed in 4.293 s, 3.9 s and 5.011 s; a second request during a run got 409; cgroup lifetime memory peak 90,185,728 bytes against the 450,000,000 byte limit (container limit 536,870,912 bytes); CORS allowed only the Pages origin. These were measured on the free tier on one day.

**Hosted experiment at revision `0c2b723`** (reported by the project owner, historical; `docs/feasibility/gate-b-historical-observations-0c2b723.md`): the hosted Report had the same Evidence_Hash as the recorded one and compared `identical`; 22 of 22 executions completed; the engine took 63 seconds against the 60 second design target. That is a target deviation recorded for the owner's decision. It is not a Gate B result.

**Gate B** (final release acceptance): **decided by the project owner on 2026-12-04: PASS with documented exceptions** (`docs/feasibility/gate-b-results.md`, proposal in `docs/feasibility/gate-b-decision-proposal.md`). Measured on one deployment on one day (Backend revision `36a5c8b` on Render Free, Frontend `de60313`), not benchmarks:

- Three hosted reference Runs completed 22 of 22 executions with the same Evidence_Hash. The hosted Reports compared `identical` to the CLI Report and to the recorded Report, including a Report downloaded from a live run in the browser.
- A concurrent request was rejected with 409 `busy` and the matching run id. Run start was accepted in 0.41 to 0.42 s. The Report was 34,240 bytes. Frontend and Backend were compatible (schema major 1).
- Memory: cgroup lifetime peaks of 111,538,176 and 106,057,728 bytes against the 450,000,000 byte limit, with sufficient evidence. These are upper bounds for the whole container, not per request.
- Zero-cost re-check: Render Free and Cloudflare Free with no payment method or add-on, **confirmed by the owner** (no capture is stored in the repository).

**Accepted deviations.** The runs took 61.41 s, 66.93 s and 66 s against the 60 s design target. The owner accepted these as documented design-target deviations, not failed criteria.

**Not measured, and not claimed.**
- *Cold start and recovery after hibernation* (Requirement 19.6): hibernation could not be established. The first request after an attempted idle period took 1.10 s, which is an observed first-request latency, not a cold start. Requirement 19.6 allows a recorded reason, and the owner accepted it.
- *Frontend reachability while the Backend is in confirmed hibernation* (Requirement 19.10): not observed on production. The site is static and the recorded-evidence path was checked locally with no Backend. The owner accepted this limitation. It stays Partial in the matrix.
- *Runtime defaults* (Task 17.3): unchanged. `docs/limits.md` records each value and its evidence. The 90 s health wait and the 25 MiB report retention budget have no measurement and are not claimed as validated. Opening the page while the Backend sleeps shows "Backend: unavailable" with a Retry button, and the recorded evidence stays usable.

## Limitations

> GhostProof measures fault detection by the claimed tests on one synthetic experiment. It does not prove correctness or complete requirement satisfaction, does not infer line coverage, and does not classify surviving mutants as equivalent or non-equivalent. Baseline stability sampling does not prove the tests are free of flakiness. Integrity checks and evidence hashes detect changes relative to reviewed inputs and do not establish authenticity.

More, in `docs/limitations.md`:

- Detection by the claimed tests is not line coverage, and requirement-associated does not mean requirement-specific.
- Surviving mutants are not classified as equivalent or non-equivalent.
- Integrity checks and the Evidence_Hash detect change relative to reviewed inputs. They do not prove authenticity or correctness. Checksums and CI give reproducibility and change detection, not tamper-proof security.
- GhostProof does not guarantee identical outcomes for flaky, unstable or timing-dependent executions.
- Subprocesses and disposable copies give repeatability, not secure sandboxing. See `docs/threat-model.md`: the trusted base is the reviewed release and its bundled Fixtures, and malicious tests, compromised hosting and dishonest repository administrators are out of scope. The allowed-origins (CORS) setting is not authorization.
- WCAG 2.2 Level AA is the accessibility **target**, not a certification. Automated checks passed in Chrome. No screen-reader or user testing has been done.
- Optional workbench features (Ghost Replay, Evidence Chain, Detection Matrix, test-file differences) are not implemented.

## Documentation

| Document | Purpose |
|---|---|
| `docs/reproducibility.md` | Re-run and compare the experiment |
| `docs/limitations.md` | Everything GhostProof does not claim |
| `docs/threat-model.md` | Trusted base, isolation, out-of-scope threats |
| `docs/verification-matrix.md` | Every acceptance criterion with its evidence and status |
| `docs/report-contract.md`, `docs/canonical-json.md`, `contracts/` | Report and encoding contracts |
| `docs/fixtures/payment_retry.md` | Fixture contract, frozen CC-1, measured results |
| `docs/ui-design.md`, `docs/ui-verification/` | Approved design and browser checks |
| `docs/feasibility/` | Gate A results, Gate B procedure and results template |
| `docs/release/packaging-verification.md` | Backend packaging check |
| `docs/architecture.md` | How the engine, Backend and Frontend fit together |
| `docs/submission/` | Demo script, Devpost text, Kiro usage, release checklist |
| `docs/release/release-readiness.md` | What was verified for release and what is still human-only |
| `docs/kiro-hook-proposal.md` | A proposed, not activated, Kiro hook |

## Built with Kiro

The project follows a Kiro spec: 21 requirements, a design and a task plan with human approval points in `.kiro/specs/ghostproof-mvp/`, and four steering files in `.kiro/steering/` that every session loaded. A bounded hook is proposed in `docs/kiro-hook-proposal.md` and is not active. The narrative is in `docs/submission/kiro-usage.md`.
