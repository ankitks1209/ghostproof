# Reproducing the reference experiment

Anyone can re-run the experiment and check it against the committed evidence. You need Python 3.12 and a Linux or macOS machine. No account, key or network access to GhostProof's own hosting is needed.

## 1. Set up

```bash
git clone https://github.com/ankitks1209/ghostproof.git
cd ghostproof
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements/dev.txt
.venv/bin/python -m pip install --no-deps -e .
```

`requirements/dev.txt` pins pytest and its dependencies. The Report records those versions, and two Reports with different runtime versions are `not comparable`. The engine itself needs only Python 3.12, the standard library and pytest (Requirement 12.5).

## 2. Run the reference experiment

```bash
.venv/bin/python -m ghostproof.cli run payment_retry --out my-report.json --environment-label local
```

This uses the same engine path as the hosted Backend (12.4). It runs the two baseline samples for each claim, then every generated mutant and the predeclared controlled challenge CC-1 against both test suites. Locally it takes a few seconds.

## 3. Compare with the recorded evidence

```bash
.venv/bin/python -m ghostproof.cli compare evidence/recorded/payment_retry.json my-report.json
```

Expected: `identical` and exit code 0. `compare` checks each Report's Evidence_Hash and accounting invariants first, ignores `run_metadata` (run id, timestamps, revision, evidence source, environment label), and then compares the Evidence_Payloads. It prints `different` or `not comparable` with every differing field path otherwise, and exits with 2 if either file is not a valid Report.

The committed Report, recorded on macOS at revision `4e59e35`, has Evidence_Hash:

```
31c51b18b3f4172d98e1a1aed332df079a9b56c4276609a756e42c5077cd1ecb
```

CI produces a fresh Report on Linux for every push and compares it with the recorded one. It was `identical` on the first run (`.github/workflows/ci.yml`).

## 4. What you should see

| Suite | Requirement | Generated mutants killed | Survived | CC-1 |
|---|---|---|---|---|
| weak | PAY-001 | 2 of 4 | 2 | n/a |
| weak | PAY-003 | 1 of 2 | 1 | SURVIVED |
| improved | PAY-001 | 4 of 4 | 0 | n/a |
| improved | PAY-003 | 2 of 2 | 0 | KILLED |

All unmodified baselines PASS and no mutant was discarded. Three generated mutants survive the weak suite and are killed by the improved one. These are measured results of one small synthetic experiment. See `docs/limitations.md` for what they do not mean. CC-1 was not a blind experiment (`docs/fixtures/payment_retry.md`).

## 5. Check the evidence files themselves

```bash
.venv/bin/python scripts/check_snapshot_fresh.py              # snapshot and bundled copies match the Fixture
.venv/bin/python -m pytest tests/engine/test_recorded_evidence.py -q   # pinned digests, strict parse, snapshot verification
cd frontend && npm ci && npm test && npm run verify:evidence   # the browser code reads the same bytes and recomputes the same hash
```

The Frontend recomputes the Evidence_Hash in TypeScript with Web Crypto and gets the same value as Python. A shared set of Canonical_JSON vectors (`contracts/canonical-vectors.json`) keeps the two encoders in agreement.

## 6. When two Runs can differ

Reproducibility is claimed only for this bundled, reviewed, deterministic Fixture under matching Comparable_Inputs, and only when neither Report contains TIMEOUT, INFRASTRUCTURE_ERROR, NOT_RUN, UNSTABLE_BASELINE or a not-run baseline (Requirement 11.7). A Report that contains one of those is outside the claim, and CI still runs the comparison. GhostProof does not guarantee identical outcomes for flaky, unstable or timing-dependent executions (11.13). A slow machine can turn a result into TIMEOUT. That is reported, not hidden.

## 7. Checking a hosted or downloaded Report

Download the JSON from the Frontend (it is the exact Canonical_JSON the Backend served) and run `compare` against the recorded Report. A live Report has `evidence_source: live` and its own `run_metadata`, so only the Evidence_Payload is compared. The Evidence_Hash identifies the measured content. It does not prove who produced it (`docs/limitations.md`).
