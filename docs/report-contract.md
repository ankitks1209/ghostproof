# Report contract

Published structure: `contracts/report.schema.json` (generated from `ghostproof/engine/report.py` by `scripts/export_report_schema.py`; a test fails if it is stale). Serialization: Canonical_JSON (`docs/canonical-json.md`).

A Report has four top-level fields: `evidence_hash`, `limitations_statement`, `evidence_payload`, `run_metadata`.

- `evidence_hash` is the SHA-256 of the Canonical_JSON of `evidence_payload`. It identifies content. It does not prove authenticity or correctness.
- `run_metadata` (run id, `evidence_source`, `run_status`, timestamps, provenance, diagnostics) is volatile and is **not** part of the hash or of `compare`.
- `comparable_inputs` (engine and schema version, manifest and file digests, operator configuration, pytest argv template, execution configuration, runtime versions) decide whether two Reports are comparable.
- Mutants carry `mutant_source_sha256`, the SHA-256 of the exact bytes of the complete mutated file. `controlled_challenges[].source_sha256` is defined the same way. CC-1 results stay in `challenge_results` and are excluded from every count and adequacy value.
- No duration schema exists (K4 to K6 are deferred). Clients may show `started_at` and `finished_at` as "between recorded timestamps".

## Invariants checked on parse and before serialization

Each violation names the field path.

1. The inventory is in the documented order (file, location, operator index, family, normalized replacement) and `mutant_id` values are unique.
2. `claim` lists are sorted and unique. An empty claim has baseline `EMPTY_CLAIM` and every result `EMPTY_CLAIM`. A baseline of `BASELINE_FAILED` or `UNSTABLE_BASELINE` means every result is `NOT_RUN`.
3. For every (scenario, requirement), `mutant_results` keys equal exactly the planned mutants associated with the requirement, and `challenge_results` keys equal the challenges targeting it.
4. `summary.counts` has all 11 Outcome codes and equals the tally of `mutant_results` only. `planned_mutants` equals the number of associated mutants and the sum of the counts. `adequacy` is `{killed, conclusive}` or `"N/A"`. `incomplete_analysis` is true exactly when some mutant or challenge result is inconclusive.
5. Every inconclusive result has a non-null `reason`.
6. `comparisons` equal the lists recomputed from the results.
7. `evidence_hash` matches the payload (error code `evidence_hash_mismatch`). The schema major version must be 1.

## Fixture_Snapshot

`evidence/recorded/payment_retry.snapshot.json` carries the exact text of the manifest and every allowed file, so a client can show fixture source next to a Report. It is outside the Evidence_Payload. It is accepted as verified context only when the `evaluated_source_revision` equals the Report's **and** the manifest digest, every file digest and the production-code digest recomputed from the snapshot text equal the Report's `comparable_inputs`. Revision equality is necessary but not sufficient. It shows consistency with recorded digests, not authenticity.
