# Design Document

## Overview

GhostProof measures, by experiment, whether the tests that claim to verify a requirement detect controlled faults injected into that requirement's implementation. This design realizes the approved requirements for the MVP: a framework-independent `Verification_Engine`, a local `CLI`, a FastAPI `Backend`, and a React/TypeScript/Vite `Frontend`, with a bundled synthetic payment-retry Fixture evaluated across two Scenarios (`weak`, `improved`).

The design resolves every item in the requirements' "Deferred to design.md" list: identifier formats, the Fixture_Manifest schema, the Canonical_JSON serialization contract (self-defined, no RFC 8785 dependency), deterministic AST traversal and operator mappings, chained-comparison and nested-symbol handling, expression normalization, the fixed pytest argument array and environment allowlist, the Phase_Result capture mechanism, subprocess termination, API schemas and the error-code catalog, report schema versioning, and Frontend component structure.

### Confirmed decisions (previously open)

Per the approved brief and steering, the following provisional values and policies are confirmed for the MVP and recorded here as configuration defaults, still subject to replacement by Feasibility_Gate measurements where noted:

- Execution_Timeout = 30 s; Run_Deadline = 10 min (upper bound, replaced by the bounded maximum measured in Gate B); Run-start response ≤ 2 s; health wait before "unavailable" = 90 s; status poll interval 1–5 s; aggregate memory ceiling = 450 MB; report retention = latest 5 terminal live Reports with a bounded size budget.
- Output bounds (provisional, D05): captured stdout and stderr 64 KiB each per subprocess; structured execution-record file 2 MiB; diagnostic text 4 KiB per result; Report 5 MiB; report retention budget 25 MiB (5 × maximum Report size, proposed here because the requirements left it open).
- Supported execution platforms: Linux and macOS only (POSIX process groups). Windows is not supported for execution in the MVP.
- Baseline_Sample_Count = 2.
- `NOT_RUN` for Mutants/Controlled_Challenge of a pair whose Baseline_Outcome is `BASELINE_FAILED` or `UNSTABLE_BASELINE` (reason = the Baseline_Outcome), and `EMPTY_CLAIM` for Mutants and the Controlled_Challenge of an empty Claim. This confirms the two Items Requiring Human Approval in the requirements.
- License: MIT.

These remain **provisional numeric limits** and are not proven capabilities; Gate A and Gate B replace them with measured values before they become committed configuration defaults (Requirement 19.9). The numbers above are design targets, not benchmark results.

### Design targets, not guarantees

A complete reference Run under 60 seconds is a design target. GhostProof does not prove correctness or complete requirement satisfaction; it measures fault detection by the claimed tests. Integrity checks and the Evidence_Hash detect change relative to reviewed inputs; they do not establish authenticity.

## Architecture

```mermaid
flowchart TD
  subgraph Engine["Verification_Engine (pure Python 3.12 + stdlib + pytest)"]
    FR[Fixture_Registry]
    MP[Manifest_Parser / Printer]
    MC[Marker_Collector]
    ME[Mutation_Engine]
    TR[Test_Runner]
    OC[Outcome_Classifier]
    AGG[Evidence Aggregator]
    RS[Report_Serializer]
  end
  CLI[CLI] --> Engine
  subgraph Back["Backend (FastAPI)"]
    RC[Run_Controller]
    API[JSON API]
  end
  API --> Engine
  RC --> Engine
  FE[Frontend React/TS/Vite] -->|JSON over HTTP| API
  FE -. bundled static .-> REC[Recorded_Report]
  CI[CI_Workflow] --> CLI
```

**Layering and independence.** The `Verification_Engine` is a standalone Python package importable with only Python 3.12, the standard library, and pytest. It has no import of FastAPI, React, or any hosting SDK (Requirement 12.5). The `CLI` and `Backend` are thin adapters that call the identical engine code path (Requirement 12.4). The `Frontend` talks to the `Backend` only through the JSON API and additionally bundles a static `Recorded_Report`.

**Execution model.** A Run evaluates one Fixture across both Scenarios and produces one Report. Each Execution is one bounded pytest subprocess operating inside a fresh Disposable_Copy. The Backend runs a single active Run at a time (no queue).

### Package layout

```
ghostproof/
  engine/
    __init__.py
    registry.py        # Fixture_Registry, integrity + scenario checks
    manifest.py        # Manifest_Parser, Manifest_Printer, Manifest model
    digests.py         # File_Digest, Manifest_Digest, Production_Code_Digest
    markers.py         # Marker_Collector (pytest collection)
    mutation.py        # Mutation_Engine, operator families, Mutant_ID
    runner.py          # Test_Runner, Disposable_Copy, subprocess bounding
    plugin.py          # in-repo pytest plugin emitting Phase_Results JSONL
    classify.py        # Outcome_Classifier, Outcome_Precedence
    evidence.py        # Evidence_Payload / Run_Metadata assembly, Evidence_Hash
    canonical.py       # Canonical_JSON encoder/decoder (self-defined)
    report.py          # Report model, Report_Serializer
    run.py             # Run orchestration (engine entry point)
  cli/__init__.py      # argument parsing, run + compare commands
  backend/app.py       # FastAPI app, Run_Controller
  fixtures/
    payment_retry/     # the one bundled Fixture (Fixture_Root)
contracts/             # manifest.schema.json, report.schema.json, openapi.json (committed)
docs/                  # canonical-json.md, threat model, feasibility gate procedures/results
frontend/              # Vite React/TS SPA, bundles a Recorded_Report
```

## Components and Interfaces

### Fixture_Registry (`registry.py`)

Discovers and validates Fixtures from the bundled `ghostproof/fixtures/` directory only (Requirement 1.1). Load-time checks, each causing exclusion with a recorded reason on failure:

1. Every file in the Fixture_Root appears in Allowed_Files and every Allowed_Files entry exists (1.2). Real `__pycache__` directories are skipped: bytecode caches (written by `pip install`, `compileall` or an import) are not Fixture content, are never copied into a Disposable_Copy, and are never executed. A symbolic link or file named `__pycache__` is still checked.
2. Each Payload_File's SHA-256 equals its declared File_Digest (1.3).
3. No Allowed_Files entry is absolute, contains `..`, or resolves outside Fixture_Root → reason `"path outside fixture root"` (1.9).
4. No symlink in Fixture_Root targets outside Fixture_Root → reason `"symbolic link outside fixture root"` (1.10). Resolution uses `os.path.realpath` and `Path.is_symlink`; the real target must be within the resolved Fixture_Root.
5. Every Symbol_Association references an existing file and qualified symbol in Production_Code (1.6).
6. Exactly two Scenarios named `weak` and `improved` (2.1); both share the same Production_Code_Digest, Symbol_Associations, and Controlled_Challenges (2.2).
7. Any non-test file differing between Scenarios → exclude, record each path (2.3). (With shared Production_Code this is structural: the registry confirms that only declared test files are Scenario-specific.)
8. The actual set of test files present for a Scenario equals its declared test files (2.6).
9. File partition (D04): `allowed_files` equals exactly {manifest path} ∪ `production_files` ∪ weak test files ∪ improved test files; these sets are pairwise disjoint; the keys of `file_digests` equal `allowed_files` minus the manifest path. Violations exclude the Fixture with the offending paths (1.2, 2.6).
10. Source encoding (D01): every Production_Code file is valid UTF-8, has no BOM, and declares no non-UTF-8 coding cookie; otherwise exclude with reason `"unsupported source encoding"`.
11. Each qualified symbol resolves to exactly one function node; zero matches → missing reference (1.6); more than one → reason `"ambiguous symbol"`.

The registry computes the Manifest_Digest at load time and records it in the Comparable_Inputs of every Report (1.8). The MVP bundles exactly one Fixture (1.7). The Verification_Engine repeats the Allowed_Files/File_Digest verification at Run start (1.4).

Interface:

```python
class Fixture: ...            # frozen: fixture_id, root, manifest, scenarios
class FixtureRegistry:
    def load_all(self) -> tuple[dict[str, Fixture], list[ExclusionRecord]]: ...
    def get(self, fixture_id: str) -> Fixture | None: ...
```

### Manifest_Parser / Printer (`manifest.py`)

Parses well-formed JSON into a `Manifest` and prints a `Manifest` back to canonical manifest JSON. Strict: malformed JSON, a missing required field, or an unknown field returns an error naming the field/location and reason (3.2). Additional errors: undeclared requirement identifier referenced by a Symbol_Association/Controlled_Challenge (3.3); duplicate Fixture_Requirement identifier (3.4); a File_Digest declared for the Fixture_Manifest's own path → `"self-referential manifest digest"` (3.7). The printer output is always parser-accepted (3.5), and parse∘print is identity on valid manifests (3.6, round-trip).

The Fixture_Manifest lists itself in Allowed_Files, contains no digest of itself, and contains no Claims (Claims come only from markers).

**Manifest contract (D04).** Path: `ghostproof-fixture.json` at the Fixture_Root. Published as `contracts/manifest.schema.json`.

```json
{
  "manifest_version": 1,
  "fixture_id": "payment_retry",
  "title": "Payment retry policy",
  "description": "Synthetic payment-retry module with weak and improved test suites.",
  "requirements": [{"id": "PAY-003", "text": "Retry only transient failures, at most 3 attempts."}],
  "production_files": ["payment/retry.py"],
  "symbol_associations": [
    {"requirement_id": "PAY-003", "symbols": ["payment/retry.py::RetryPolicy.should_retry"]}
  ],
  "scenarios": {
    "weak": {"test_files": ["tests_weak/test_retry.py"]},
    "improved": {"test_files": ["tests_improved/test_retry.py"]}
  },
  "controlled_challenges": [
    {"id": "CC-1", "requirement_id": "PAY-003", "description": "Off-by-one attempt limit",
     "modification": {"file": "payment/retry.py", "find": "attempt < self.max_attempts",
                      "replace": "attempt <= self.max_attempts"}}
  ],
  "allowed_files": ["ghostproof-fixture.json", "payment/retry.py",
                    "tests_improved/test_retry.py", "tests_weak/test_retry.py"],
  "file_digests": {"payment/retry.py": "<sha256>", "tests_improved/test_retry.py": "<sha256>",
                   "tests_weak/test_retry.py": "<sha256>"}
}
```

Validation rules (each failure names a JSON-pointer location and reason): every field above is required and no other field is accepted, at every nesting level; types are checked per field (strings non-empty, lists of strings, digests 64 lowercase hex); duplicate JSON object keys are rejected through an `object_pairs_hook`; duplicate entries are rejected in `requirements[].id`, `controlled_challenges[].id`, `production_files`, each `test_files`, `allowed_files`, and each `symbols` list; requirement and Fixture ids match the identifier patterns; `scenarios` has exactly the keys `weak` and `improved`; a symbol is `<relpath>::<dotted qualname>` and its relpath must be in `production_files`; a challenge `modification.file` must be in `production_files`. The MVP requires exactly one Controlled_Challenge (6.1). A Controlled_Challenge `find` string must occur exactly once in the file; otherwise the challenge records `INFRASTRUCTURE_ERROR` with error code `challenge_apply_failed` (6.5).

### Marker_Collector (`markers.py`)

Runs pytest collection on each Scenario in a Disposable_Copy and maps each Requirement_Marker to exact node IDs (4.1). The collection subprocess passes only that Scenario's declared test files (sorted) as targets with `--collect-only`, and is bounded by the same timeout, output limits, and cleanup rules as any Execution (D05). Node IDs per Claim are recorded in lexicographic order (4.2). The in-repo plugin (below) records the collected item inventory and each item's `req` markers from `item.iter_markers("req")` in its `pytest_collection_finish` hook, so markers are read from collected items rather than from stdout.

Marker validation (D02): each `req` marker must have exactly one positional argument, that argument must be a `str`, and it must have no keyword arguments; otherwise the Run fails with `"malformed requirement marker"` and the node ID (4.4). A string argument that is not a declared Fixture_Requirement fails the Run with `"undeclared requirement marker"` (4.3). Several `req` markers on one item (including class- or module-level markers) are allowed; the same identifier applied twice to one item counts once. Errors are reported for the first offending node ID in sorted order, with the full list in diagnostics.

Collection reconciliation: the collection result is accepted only when the session-completion record is present and the exit status is 0 (items collected) or 5 (nothing collected, which yields empty Claims). Exit status 2 with collection-error records fails the Run with `"baseline collection error"`, the Scenario, and the normalized error (4.6). A timeout fails the Run with error code `collection_timeout`. Any other combination fails the Run with error code `collection_infrastructure_error`.

Failures that fail the whole Run: undeclared marker identifier → `"undeclared requirement marker"` + node ID (4.3); malformed marker → `"malformed requirement marker"` + node ID (4.4); a baseline collection error on unmodified code → `"baseline collection error"` + Scenario + pytest error text (4.6). An empty Claim (no marker for a declared requirement in a Scenario) is not a Run failure; it yields Baseline_Outcome `EMPTY_CLAIM` and Outcome `EMPTY_CLAIM` for every associated Mutant and for the Controlled_Challenge targeting that requirement (4.5), handled by the classifier.

### Mutation_Engine (`mutation.py`)

Parses Production_Code with stdlib `ast` and generates Mutants from three families only (5.1): Comparison_Replacement, Boolean_Connector_Replacement, Boolean_Negation. Mutation applies at every eligible location inside every Associated_Symbol and nowhere outside (5.2).

**Source handling (byte-preserving, D01).** Each Production_Code file is read as raw bytes and never re-encoded. The registry guarantees UTF-8 without BOM (check 10), so `ast` positions and file bytes share one coordinate system. Python's `ast` reports `lineno`/`end_lineno` as 1-based line numbers and `col_offset`/`end_col_offset` as **UTF-8 byte offsets** within the line, not character offsets. The engine splits the file bytes with `bytes.splitlines(keepends=True)`, which splits only on `\n`, `\r\n`, and `\r` (the terminators the Python tokenizer counts; `str.splitlines` also splits on `\x0c`, `\x1c`, and others and would shift line numbers). It builds a table of absolute line-start byte offsets and converts a position to `line_start[lineno - 1] + col_offset`. A Mutant replaces exactly one byte range `[start, end)` with replacement bytes. Every byte outside that range, including LF/CRLF/CR line terminators, indentation, comments, and trailing whitespace, is copied unchanged (5.6, 5.9). Nothing is regenerated with `ast.unparse`. The bundled files on disk are never written (5.9).

**Operator location (gap scanning, approved deviation from `tokenize`).** `ast` gives spans for expressions, not operators. The engine scans the small byte gap between sibling operands, which holds only whitespace, parentheses, comments, continuations and the operator, skipping comments, and requires exactly one operator of the expected kind. This works unchanged for LF, CRLF and CR files and needs no character-to-byte conversion. The rules are the same as for token location:
- Comparison_Replacement at operator index *i* of an `ast.Compare`: the operator token(s) lying after the end of the preceding operand (`left` for *i* = 0, otherwise `comparators[i-1]`) and before the start of `comparators[i]`, skipping comments, `NL` tokens, and closing parentheses of the preceding operand. Exactly one operator must be found there; otherwise the location is discarded with reason `unlocatable_operator`.
- Boolean_Connector_Replacement: the `and`/`or` `NAME` tokens between consecutive `values` of the selected `ast.BoolOp` that lie outside every child node span.
- `not` removal: the `not` `NAME` token at the start of the `ast.UnaryOp(Not)` span and the whitespace up to its operand.

**Operation definitions.**
- Comparison_Replacement: one Mutant per eligible operator position in each `ast.Compare`, with the fixed mapping `==`↔`!=`, `<`↔`<=`, `>`↔`>=`; `is`, `is not`, `in`, `not in` are never mutated (5.11). **Chained comparisons** (`a < b <= c`, `a < b in c`) yield one Mutant per eligible position; ineligible positions in the same chain are left alone. The replaced range is the operator token only.
- Boolean_Connector_Replacement: one Mutant per `ast.BoolOp` node. The node has a single operator, so all of that node's connector tokens are flipped together (`a and b and c` → `a or b or c`), which is one logical operation on one node. Nested `BoolOp` nodes are separate locations.
- Boolean_Negation (5.12): one Mutant per supported Conditional_Predicate, replacing the predicate span with `not (<original bytes>)`, and one Mutant per existing `ast.UnaryOp(Not)`, removing the `not` token. **Supported Conditional_Predicate node types** (fixed list): the `test` of `ast.If`, `ast.While`, `ast.IfExp`, and each entry of `ast.comprehension.ifs`. Assertions and other boolean contexts are not predicate-negated.

**Structural verification (Boolean precedence and multiline expressions).** After splicing, the engine parses the mutated file and compares `ast.dump(tree, include_attributes=False)` with an expected tree: the original tree with only the selected node changed. If precedence regrouped the expression (for example, flipping the inner `and` in `x or a and b` gives `x or a or b`, which parses as one flattened `or` node), the engine retries once with the selected expression span wrapped in parentheses, which stays inside that span. If the structure still differs, or the text does not parse, the transformation is discarded with reason `structure_mismatch`. Text that parses but fails Python 3.12 `compile()` is kept and classified `INVALID_MUTANT` (5.7). Multiline expressions need no special case: byte ranges may cross line terminators, and terminators inside the original span are copied verbatim.

**Symbol resolution and deterministic ownership (5.3, 5.13).** A qualified symbol `<relpath>::<dotted qualname>` (for example `payment/retry.py::RetryPolicy.should_retry`, or `payment/retry.py::outer.inner` for a nested function) resolves to exactly one `FunctionDef`/`AsyncFunctionDef` (registry check 11). A symbol's eligible region is its `body` statements, including nested function and class bodies, and excluding decorators, argument defaults, and annotations. For each source location:
- The **covering set** is every Associated_Symbol whose eligible region contains the location. Function nodes nest strictly, so the covering set is a chain.
- The **owner** is the innermost symbol of the covering set. Its qualified name is the `qualified_symbol` in the Mutant_ID.
- The Mutant's requirements are the union of Fixture_Requirements associated with any symbol in the covering set. Exactly one Mutant exists per location and logical operation, however many associations cover it.

**Determinism and ordering.** Discovery may use `ast.walk`, but the final inventory is always sorted by relative file path, then source location (start byte offset, end byte offset, operator index), then Mutation_Operator_Family name, then normalized replacement expression (5.4). Generating twice yields identical ordered Mutant_IDs and byte-identical Mutant bytes (5.5). Discarded transformations are excluded from the inventory and listed in a discard record with location and reason (`no_op`, `unlocatable_operator`, `structure_mismatch`), plus per-reason counts (5.8).

**Mutant_ID (stable, test-independent).** Derived only from the Production_Code_Digest, relative file path, owner qualified symbol name, source location, Mutation_Operator_Family, and the normalized original and replacement expressions (5.14). The source location is `[start_line, start_col_byte, end_line, end_col_byte, operator_index]`, where `operator_index` is the Compare operator position for Comparison_Replacement and `-1` otherwise, so each position of a chained comparison gets a distinct ID. Normalized expressions are `ast.unparse` of the original and mutated sub-expressions. Format:

```
m1-<sha256 hex of Canonical_JSON([prodcode_digest, relpath, qualified_symbol,
                                  [L, C, EL, EC, op_index], family, norm_orig, norm_repl])>
```

The full 64-hex digest is used. The engine does not assume digests never collide: after generation it checks that all Mutant_IDs are distinct and that no two Mutants share a derivation record, and any duplicate fails the Run with error code `mutant_id_collision` listing the records. No Scenario test file enters the derivation, so both Scenarios share one Planned_Mutant_Inventory with identical Mutant_IDs (5.15, 2.4). Because the location is a byte offset and the Production_Code_Digest covers every byte, any change to Production_Code bytes, including whitespace, may change Mutant_IDs; that is intended.

**Required mutation test cases.** Non-ASCII identifiers and string literals before a mutated operator on the same line; CRLF and CR line endings; chained comparisons mixing eligible and ineligible operators; `and`/`or` precedence regrouping; comments and line breaks between operands and operators; multiline parenthesized predicates; nested and overlapping Symbol_Associations (a method and a nested function both associated).

The Report labels generated Mutants "requirement-associated" and omits any claim a Mutant is specific to one requirement (5.10).

### Test_Runner (`runner.py`) and the pytest plugin (`plugin.py`)

For each Execution the Test_Runner: creates a fresh Disposable_Copy (temp dir) (8.1); for a Mutant/Controlled_Challenge, writes the modified source into the copy; verifies the copy's Production_Code digest equals the expected digest before launch (8.5) — mismatch → `INFRASTRUCTURE_ERROR` reason `"code digest mismatch"` (8.6); launches one pytest subprocess with the fixed argument array (8.2); enforces the effective timeout (8.7, D05); captures Phase_Results; deletes the Disposable_Copy when done (8.8). Inability to create the copy, launch, or read results → `INFRASTRUCTURE_ERROR` with reason (8.9).

**Disposable_Copy layout (D02).** `<tmp>/gp-<random>/work/` holds only the Production_Code files and the selected Scenario's declared test files, at their relative paths. The other Scenario's tests and the Fixture_Manifest are not copied. `<tmp>/gp-<random>/control/` holds GhostProof's trusted `pytest.ini`, the structured record file, and captured output. Keeping control files in a sibling directory means no Fixture path can collide with them.

**Fixed pytest argument array** (order fixed, defined in the release, no shell interpretation, argv list, 8.2). The interpreter is `sys.executable` of the engine process (or the interpreter explicitly configured for the release), never a `python` looked up on `PATH`:

```
[<sys.executable>, "-X", "utf8", "-m", "pytest",
 "-c", "<DISPOSABLE>/control/pytest.ini", "--rootdir", "<DISPOSABLE>/work",
 "--noconftest", "--strict-markers",
 "-p", "no:cacheprovider",
 "-p", "ghostproof.engine.plugin",
 "--ghostproof-report", "<DISPOSABLE>/control/records.jsonl",
 "-q", "--no-header", "-o", "addopts=",
 <targets>]
```

`<targets>` is `--collect-only` followed by the Scenario's declared test files (sorted) for Marker_Collector collection, or the Claim node IDs (lexicographic) for an Execution. Targets are passed as absolute paths below `<DISPOSABLE>/work`: with the trusted ini outside the rootdir, pytest 9.2 builds node IDs without the file part for relative arguments, which would make IDs ambiguous (verified). pytest runs with `cwd` = `<DISPOSABLE>/work`.

**Trusted pytest configuration** (8.3). `-c` forces GhostProof's ini, so `pytest.ini`, `pyproject.toml`, `tox.ini`, and `setup.cfg` in the Fixture are ignored. `--noconftest` disables all `conftest.py` loading for the MVP, so Fixtures cannot use conftest fixtures. The trusted ini contains only:

```
[pytest]
markers =
    req(id): GhostProof requirement marker
xfail_strict = false
console_output_style = classic
```

`xfail_strict = false` keeps an xpass reported as passed with `wasxfail`. A test that sets `xfail(strict=True)` itself overrides the ini and pytest then reports a failure (`[XPASS(strict)]`); the plugin records that as an `xpassed` call, so a strict xpass can never look like a call-phase failure or a kill (verified by an integration test). Third-party plugin autoload is disabled with `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, the cache with `-p no:cacheprovider`, and `-o addopts=` plus the stripped `PYTEST_ADDOPTS` environment variable remove injected options. Test-order randomization is never enabled and no randomization plugin can load.

**Environment allowlist** (fixed, 8.4): the subprocess receives only `PATH=/usr/bin:/bin`, `PYTHONPATH=<DISPOSABLE>/work` (plus the GhostProof source directory when the engine is not installed into the interpreter), `PYTHONHASHSEED=0`, `PYTHONDONTWRITEBYTECODE=1`, `PYTHONNOUSERSITE=1`, `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, `LC_ALL=C.UTF-8`, `LANG=C.UTF-8`, `HOME=<DISPOSABLE>/control`, and `TMPDIR=<DISPOSABLE>/control/tmp`. All other variables are stripped. The names and normalized values are recorded in the Comparable_Inputs (8.10).

**Phase_Result capture: in-repo pytest plugin (chosen mechanism, D02).** GhostProof ships a trusted pytest plugin, loaded explicitly with `-p`, that writes one JSON object per line to the `--ghostproof-report` path. It records:
- `pytest_collectreport`: a `collect_error` record for each failed collector (node ID, stable error code `collection_failed`, exception type name, bounded scrubbed text).
- `pytest_collection_finish`: one `inventory` record listing every selected item node ID with its `req` markers (positional args and keyword-arg names, with non-string values recorded by type name), so the exact executed set is known.
- `pytest_runtest_logreport`: one `phase` record per node ID and phase. Normalized states: setup `passed|error|skipped`; call `passed|failed|skipped|xfailed|xpassed` (`skipped` + `wasxfail` = `xfailed`, `passed` + `wasxfail` = `xpassed`); teardown `passed|error`.
- `pytest_sessionfinish`: a final `complete` record with pytest's `exitstatus` and the count of records written.

**Justification over junitxml/`--json-report`:** junitxml collapses setup/call/teardown into one record and loses the xfail/xpass distinction the precedence needs; `pytest-json-report` is a third-party plugin, which conflicts with autoload-disabled isolation. A first-party plugin gives exact per-phase fidelity (9.1) and stays inside the trusted computing base. The plugin reads no Fixture input and takes no arguments beyond the output path.

**Bounded capture (D05).** stdout and stderr are read through pipes by reader threads that keep the first 64 KiB of each, discard the rest, and record the total byte count; captured output is diagnostic only and never enters the Evidence_Payload. The record file is read only if it is at most 2 MiB; a larger file gives `INFRASTRUCTURE_ERROR` with error code `output_limit_exceeded`. All limits are provisional and measured in Gate B.

**Effective timeout (D05).** Every subprocess, including Marker_Collector collection and each baseline sample, runs with `effective_timeout = min(Execution_Timeout, run_deadline_at - now)`. If the remaining Run budget is zero or less, nothing is launched. When a subprocess is stopped because its own Execution_Timeout elapsed, the outcome is `TIMEOUT`. When it is stopped because the Run budget ran out first, the item is recorded `NOT_RUN` with reason "run deadline exceeded", so `TIMEOUT` always means the per-Execution limit.

**Process-group termination (8.7, D05; Linux and macOS only).** The subprocess starts with `start_new_session=True`, giving it its own process group. On timeout the runner sends `SIGTERM` to the group with `os.killpg`, waits 2 s, sends `SIGKILL` to the group, and waits up to 5 s for the direct child to be reaped. This terminates child processes that remain in the group. Processes that leave the group (for example by calling `setsid`) are not guaranteed to be terminated; malicious tests are outside the threat model. If the direct child is not reaped within 5 s, the Run stops with error code `termination_failed`, remaining items are recorded `NOT_RUN` with reason "run stopped", and a background reaper keeps waiting on the child (see Run_Controller). The engine refuses to start a Run on any platform other than Linux or macOS with error code `unsupported_platform`.

**Bounded cleanup (8.8, D05).** Each Disposable_Copy is removed in a `finally` block with `shutil.rmtree`, retried once after 0.5 s. A failure is recorded in `run_metadata.cleanup_failures` (error code `cleanup_failed`, placeholder path, exception type), printed to CLI stderr, and does not change any Outcome. At Run end the engine removes its Run temp root, and the Backend removes stale `gp-*` directories under its own temp root at startup.

**Evidence normalization (11.9, D03).** Before anything enters the Evidence_Payload, every Disposable_Copy path is replaced with `<DISPOSABLE>`, the interpreter path with `<PYTHON>`, and the GhostProof source directory with `<GHOSTPROOF_SRC>`. This applies to the stored pytest argument array, environment values, and normalized error details. Raw error text (scrubbed and truncated to 4 KiB) is stored only in `run_metadata.diagnostics`.

### Outcome_Classifier (`classify.py`)

Assigns exactly one Baseline_Outcome per (Scenario, Fixture_Requirement) and exactly one Outcome per (generated Mutant | Controlled_Challenge, Scenario, Fixture_Requirement) from Phase_Results and Test_Runner status, using the pytest exit code only as supporting data (9.2, 9.9). Classification is conservative: no Execution is `KILLED` unless the executed node IDs exactly equal the Claim node IDs, all phases are valid, there is no skip/xfail/xpass and no setup/teardown error, no higher-precedence condition applies, and at least one node ID failed the **call** phase (9.3). A crash, collection failure, setup/teardown error, timeout, or infrastructure fault is never a kill (9.13 override property).

**Exit-status reconciliation (D02, 9.2, 9.12).** Before precedence evaluation, the runner status, process exit status, and structured records are reconciled. Any row that does not hold produces `INFRASTRUCTURE_ERROR` with reason "invalid execution report" and never `KILLED` or `SURVIVED`:

| Process status | Required for consistency | Result |
|---|---|---|
| Killed by GhostProof at Execution_Timeout | none | `TIMEOUT` (records ignored) |
| Killed by GhostProof at the Run budget | none | `NOT_RUN`, reason "run deadline exceeded" (not classified further) |
| Killed by any other signal | none | `INFRASTRUCTURE_ERROR`, error code `unexpected_signal` |
| Record file missing, unparseable, over the limit, without a final `complete` record, with duplicate phase records for one node ID and phase, or with `complete.exitstatus` ≠ process exit status | none | `INFRASTRUCTURE_ERROR`, error code `invalid_execution_report` |
| Exit 0 | no failed call, no setup/teardown error, no `collect_error` | proceed to precedence |
| Exit 1 | at least one failed call, setup/teardown error, or strict xpass (recorded as an `xpassed` call), no `collect_error` | proceed to precedence |
| Exit 2 | at least one `collect_error` | proceed (gives `COLLECTION_ERROR`) |
| Exit 4 | `collect_error` records present (pytest reports a failing collector for a named node ID as a usage error), or no `inventory` record (unknown node ID) | with `collect_error`: proceed (gives `COLLECTION_ERROR`, `collection_failed`); without an inventory: `COLLECTION_ERROR`, error code `claim_node_not_collected` |
| Exit 5 | `inventory` record with zero items | proceed (gives `NO_EXECUTED_TESTS`) |
| Exit 3 or any other code | none | `INFRASTRUCTURE_ERROR`, error code `unexpected_exit_status` |

The exit-code assumptions (notably 2 and 4) are confirmed by integration tests against the pinned pytest version; if pytest behaves differently, the affected rows fall through to `INFRASTRUCTURE_ERROR`, which is inconclusive and safe.

**Outcome_Precedence (exact order, 9.10).** The classifier evaluates and returns the first applicable:

1. `INVALID_MUTANT` — Mutant source fails compilation.
2. `TIMEOUT`, then `INFRASTRUCTURE_ERROR` for process launch, signal, or digest failures.
3. `INFRASTRUCTURE_ERROR` for missing, malformed, or contradictory execution reports (reason `"invalid execution report"`, 9.12).
4. `COLLECTION_ERROR` — any Claim node ID fails collection (9.5).
5. `TEST_ERROR` — any Claim node ID errors in setup or teardown (9.6, 9.14).
6. `EMPTY_CLAIM`.
7. `NO_EXECUTED_TESTS` — no Claim node ID reaches the call phase (9.7).
8. `INCOMPLETE_EXECUTION` — executed node IDs differ from Claim node IDs, or any node ID is skipped/xfailed/xpassed, or some node IDs lack a call result while others have one (9.8, 9.15).
9. `KILLED` — conclusive call-phase failure with all gates above clear and a consistent exit status 1 (9.3).
10. `SURVIVED` — every node ID collected, passed setup, call, and teardown, no skip/xfail/xpass, and a consistent exit status 0 (9.4).
11. Fallback: any state that matches none of levels 1–10 is `INFRASTRUCTURE_ERROR` with error code `unrecognized_execution_state`. This makes classification total by construction (9.11).

Baseline classification maps to the Baseline_Outcome value set only (9.16): `PASS` when every sample executed exactly the Claim node IDs and all passed every phase with no skip/xfail/xpass and all samples are consistent (7.7); `BASELINE_FAILED` when samples are consistent but any shows a failure/error/skip/xfail/xpass/missing-node/timeout/infra fault, including any inconsistent reconciliation (7.2); `UNSTABLE_BASELINE` when samples differ in selected node IDs, Phase_Results, or status (7.3); `EMPTY_CLAIM` when the Claim is empty (4.5); `NOT_RUN` when a sample was not completed because of the Run_Deadline or a Run stop. Any other baseline state falls back to `BASELINE_FAILED` with error code `unrecognized_execution_state`.

**Exclusions apply to the Controlled_Challenge exactly as to generated Mutants (D02).** For a (Scenario, requirement) pair:
- Baseline `EMPTY_CLAIM` → every associated Mutant and the Controlled_Challenge targeting that requirement get `EMPTY_CLAIM`; nothing is executed (4.5).
- Baseline `BASELINE_FAILED` or `UNSTABLE_BASELINE` → every associated Mutant and that Controlled_Challenge get `NOT_RUN` with the Baseline_Outcome as reason (7.4).
- Baseline `NOT_RUN`, or the Run budget runs out before or during an item → `NOT_RUN` with reason "run deadline exceeded" (or "run stopped" after `termination_failed`) (15.5).

### Evidence aggregation and Report_Serializer (`evidence.py`, `report.py`, `canonical.py`)

**Results keying (D04).** JSON has no tuple keys. Results are stored as nested string-keyed objects: `scenarios.<scenario>.requirements.<requirement_id>.mutant_results.<mutant_id>` for generated Mutants and `...challenge_results.<challenge_id>` for the Controlled_Challenge. A Mutant associated with two requirements has a separate result under each requirement, because each requirement's Claim is executed separately. Canonical_JSON key sorting makes the order deterministic, and the parser's duplicate-key rejection guarantees identity is unique per (scenario, requirement ID, mutant/challenge ID).

**Adequacy_Ratio** per (Scenario, Fixture_Requirement) = count `KILLED` / (count `KILLED` + count `SURVIVED`) over generated Mutants only (10.1); denominator 0 → `N/A` (10.2). Controlled_Challenge outcomes are excluded from every Adequacy_Ratio and every generated-Mutant count (6.4), and reported in a separate section labeled "predeclared controlled challenge" (6.3, 6.1 declares exactly one).

**Evidence_Payload vs Run_Metadata (D03).** The Evidence_Payload holds the Comparable_Inputs and the deterministic experimental results: Production_Code_Digest, Scenario test-file digests, Claim node IDs, Baseline_Outcomes with sample Phase_Results, the Planned_Mutant_Inventory with Mutant_IDs and per-Mutant source digests, the mutation discard record, normalized Phase_Results, Outcomes with stable error codes and normalized details, Controlled_Challenge results, per-requirement summaries, and the **actual source diff** of each Mutant and the Controlled_Challenge. Run_Metadata holds volatile data and Release_Provenance: Run id, Run status and failure reason, timestamps, durations, temp paths, Evidence_Source, environment label, Evaluated_Source_Revision, full Python version, OS, raw diagnostic text, cleanup failures, and deployment metadata (11.8, 11.10). Release_Provenance stays in Run_Metadata and is never mixed into the Comparable_Inputs. A Recorded_Report records the revision that was evaluated, not the commit that contains it (11.10).

**Source differences in evidence.** Each Mutant and the Controlled_Challenge carry a diff record (first line number, original lines, mutated lines, decoded as UTF-8 with terminators stripped) and the SHA-256 of the exact bytes of the complete mutated or modified file (`mutant_source_sha256`, and `controlled_challenges[].source_sha256`, defined identically) (2.5), so evidence shows the actual fault, not just an ID. A Frontend may show a whole-file mutated source view only when the bytes it reconstructs from the verified Fixture_Snapshot and the diff hash to `mutant_source_sha256`. Otherwise it shows the changed lines only.

**Fixture_Snapshot (K1, 18.12 to 18.15).** `scripts/record_reference_report.py` (task 11.1) writes `evidence/recorded/payment_retry.snapshot.json` next to the Recorded_Report, with a copy at `frontend/src/recorded/payment_retry.snapshot.json`. Fields: `snapshot_version`, `fixture_id`, `evaluated_source_revision`, `manifest_digest`, `production_code_digest`, `file_digests` (path to SHA-256) and `files` (path to the exact text of the manifest and every Allowed_File). Text is the file's UTF-8 content with line endings untouched. The snapshot lies outside the Evidence_Payload, so it does not change the Evidence_Hash. "Same fixture revision" means the snapshot's `evaluated_source_revision` equals the Report's provenance value. The Frontend (task 15.1) reads both files as raw text with strict UTF-8 decoding (no BOM, no replacement characters), rejects duplicate keys, recomputes every digest from the snapshot text with Web Crypto, compares them with the Report's Comparable_Inputs, and checks paths and the file set. Failure withholds the fixture context and never rejects a valid Report. Tasks 15.3 and 15.5 use only verified context. A verified snapshot shows consistency with the Report's recorded digests, not authenticity. CI (task 18.1) regenerates the snapshot and fails when the committed one is stale.

**Loop-exit mutations and timeouts (9.17).** Boolean_Negation of `while` and `if` tests is retained even when the mutated loop may never end. A genuine timeout is `TIMEOUT` after the process-group kill. No Outcome is removed or reclassified because it is unfavourable. A Recorded_Report containing `TIMEOUT` is outside the 11.7 reproducibility claim, and CI still runs the comparison.

**Controlled_Challenge distinctness (6.6, 6.7).** CC-1 is a predeclared edit that is not any single generated Mutant (for example a changed default constant or an arithmetic change, not a comparison, connector, or negation replacement). The registry review check compares the CC-1 modified file's bytes with every generated Mutant's mutated bytes. A human freezes CC-1 before the Requirement 21 demonstration tests exist.

**Frontend data layer (authorized early, before Task 14).** `frontend/src/report/` holds the strict Canonical_JSON decoder and encoder (`canonical.ts`), SHA-256 through Web Crypto (`sha256.ts`), a schema validator that reads the generated `contracts/report.schema.json` (`schema.ts`), the accounting invariants (`invariants.ts`), `loadReport` (`validate.ts`), Fixture_Snapshot verification and the whole-file mutated view (`snapshot.ts`), and the bundled recorded evidence loader (`recorded.ts`). Cross-language agreement with Python is tested with `contracts/canonical-vectors.json` and by recomputing the approved Evidence_Hash. `frontend/src/components/EvidenceTables.tsx` renders accessible tables as plain semantic HTML with no visual design. The original report bytes are kept for download.

**Backend memory diagnostics (Gate B, 19.5).** A live Report's `run_metadata.diagnostics.cgroup_memory` holds the read-only cgroup v2 evidence of the Backend's container (`ghostproof/backend/cgroup_memory.py`, an exact copy of the tested Gate A module, with a test that keeps them identical). The runner reports each pytest child's pid through `runner.on_spawn` so containment of the first child is checked. Run_Metadata is outside the Evidence_Hash, so the measured payload is unchanged. The Backend also fails closed: any child that survives SIGKILL keeps the Run slot held, however the Run ended, and termination failure during Claim collection fails the Run.

**Durations (K4 to K6 deferred).** The Report does not gain a duration schema. The Frontend may show `started_at`, `finished_at`, and an elapsed time labelled "between recorded timestamps". Diagnostics use the existing structured Phase_Results only.

**Stable error codes and normalized details (D03).** Every result carries `error_code` from a fixed catalog, a `reason` string (the exact reason texts named in the requirements, such as "code digest mismatch" and "run deadline exceeded"), and a normalized `detail` object (sorted node IDs, phases, exception type name). Tracebacks and pytest output are never part of the Evidence_Payload. Catalog for results: `compile_failed`, `execution_timeout`, `launch_failed`, `unexpected_signal`, `code_digest_mismatch`, `invalid_execution_report`, `unexpected_exit_status`, `output_limit_exceeded`, `collection_failed`, `claim_node_not_collected`, `setup_error`, `teardown_error`, `empty_claim`, `no_executed_tests`, `incomplete_execution`, `call_failed`, `challenge_apply_failed`, `baseline_failed`, `unstable_baseline`, `run_deadline_exceeded`, `run_stopped`, `unrecognized_execution_state`. Run-level codes: `undeclared_requirement_marker`, `malformed_requirement_marker`, `baseline_collection_error`, `collection_timeout`, `collection_infrastructure_error`, `mutant_id_collision`, `fixture_integrity_failed`, `unsupported_platform`, `termination_failed`, `report_too_large`, `cleanup_failed`.

**Evidence_Hash.** SHA-256 of the Canonical_JSON encoding of the Evidence_Payload, stored outside the Evidence_Payload (11.3). The Report_Serializer recomputes and verifies it on every parse; a mismatch is a parse error `evidence_hash_mismatch` (11.5), so the CLI `compare` command and the Frontend both reject a Report whose payload was changed after hashing.

**Comparable_Inputs (D03)** are an object inside the Evidence_Payload: engine version, schema version, Fixture_ID, Manifest_Digest, File_Digests, operator configuration (families, comparison mapping, predicate node types), the normalized pytest argument template, execution configuration (Execution_Timeout, **effective Run_Deadline**, Baseline_Sample_Count, environment allowlist names and normalized values, SHA-256 of the trusted `pytest.ini`, output limits), and runtime versions (Python major.minor plus the installed versions of pytest, pluggy, iniconfig, and packaging, which are pinned in the release lock file). Any difference makes two Reports `not comparable`.

**Reproducibility scope (D03, 11.7, 11.13).** GhostProof claims and tests reproducibility only for the bundled, reviewed, deterministic Fixture under matching Comparable_Inputs, and only when neither Report contains `TIMEOUT`, `INFRASTRUCTURE_ERROR`, `NOT_RUN`, `UNSTABLE_BASELINE`, or a baseline `NOT_RUN`. This is tested by repeated CLI runs, the CI_Workflow comparison against the Recorded_Report, and the Gate B hosted-versus-CLI comparison. No reproducibility guarantee is made for other inputs.

**Report contract (D04).** Published as `contracts/report.schema.json`. Shape:

```json
{
  "evidence_hash": "<64 hex>",
  "limitations_statement": "<fixed text>",
  "evidence_payload": {
    "schema_version": "1.0.0",
    "comparable_inputs": {"...": "see above"},
    "production_code_digest": "<64 hex>",
    "scenario_test_digests": {"improved": {"<relpath>": "<64 hex>"}, "weak": {"<relpath>": "<64 hex>"}},
    "labels": {"generated_mutants": "requirement-associated", "baseline_method": "stability sampling",
               "survivor": "not detected by the claimed tests",
               "controlled_challenge": "predeclared controlled challenge"},
    "mutation": {
      "inventory": [{"mutant_id": "m1-...", "file": "...", "qualified_symbol": "...",
                     "location": {"start_line": 0, "start_col_byte": 0, "end_line": 0, "end_col_byte": 0, "operator_index": -1},
                     "family": "...", "original_norm": "...", "replacement_norm": "...",
                     "requirement_ids": ["..."], "mutant_source_sha256": "...",
                     "diff": {"first_line": 0, "original_lines": ["..."], "mutated_lines": ["..."]}}],
      "discards": {"counts": {"no_op": 0, "structure_mismatch": 0, "unlocatable_operator": 0},
                   "records": [{"file": "...", "location": {}, "family": "...", "reason": "..."}]}
    },
    "controlled_challenges": [{"challenge_id": "CC-1", "requirement_id": "...", "description": "...",
                               "source_sha256": "<SHA-256 of the exact bytes of the complete modified file, same rule as mutant_source_sha256>", "diff": {}}],
    "scenarios": {
      "<scenario>": {"requirements": {"<requirement_id>": {
        "claim": ["<node id>"],
        "baseline": {"outcome": "PASS", "error_code": null, "reason": null, "detail": {},
                     "samples": [{"status": "...", "phase_results": []}]},
        "mutant_results": {"<mutant_id>": {"outcome": "...", "error_code": null, "reason": null,
                                            "detail": {}, "phase_results": []}},
        "challenge_results": {"<challenge_id>": {"outcome": "...", "error_code": null, "reason": null,
                                                  "detail": {}, "phase_results": []}},
        "summary": {"planned_mutants": 0, "counts": {"<each of the 11 Outcomes>": 0},
                    "adequacy": {"killed": 0, "conclusive": 0}, "incomplete_analysis": false}
      }}}
    },
    "comparisons": {"<requirement_id>": {"weak_survived_improved_killed": [], "weak_killed_improved_survived": [],
                                         "improved_survived": []}}
  },
  "run_metadata": {"run_id": "...", "evidence_source": "live", "run_status": "completed", "failure": null,
                   "started_at": "...", "finished_at": "...", "durations": {},
                   "provenance": {"evaluated_source_revision": "...", "python_version": "...", "os": "...",
                                  "environment_label": "local", "deployment": {}},
                   "diagnostics": {}, "cleanup_failures": []}
}
```

This covers every field the Frontend reads (17.4–17.9, 18.2, 18.3). The Recorded_Report recording timestamp shown in 18.2 is `run_metadata.finished_at`.

**Invariants checked by the Report_Serializer on parse and before serialization.** Inventory sorted by the ordering key with unique Mutant_IDs; claim lists sorted and unique; for each (scenario, requirement) the `mutant_results` key set equals exactly the inventory Mutants associated with that requirement, and `challenge_results` equals exactly the challenges targeting it; `summary.counts` contains every Outcome value and equals the tally of `mutant_results` only; `planned_mutants` equals the number of associated Mutants and equals the sum of `counts` (10.4); `adequacy` is `{killed, conclusive}` from `KILLED` and `KILLED + SURVIVED` counts, or `"N/A"` when `conclusive` is 0 (10.1, 10.2); `incomplete_analysis` is true exactly when any Mutant or challenge result for the pair is inconclusive (10.5); every inconclusive result has a non-null `reason` (10.11); baseline `EMPTY_CLAIM` implies all results are `EMPTY_CLAIM`; `comparisons` match the results (10.7, 10.8). A violation is an error naming the field path (11.5).

**Canonical_JSON contract (self-defined, no RFC 8785 dependency, published in repo, 11.11):**
- Encoding: UTF-8, no BOM.
- Object keys: sorted lexicographically by Unicode code point; unique.
- Whitespace: none insignificant — `,` and `:` separators, no spaces, no trailing newline.
- Strings: minimal JSON escaping; escape only `"`, `\`, and U+0000–U+001F (control chars via `\uXXXX` lower-hex, using the short forms `\n \r \t \b \f`); all other characters, including non-ASCII, emitted literally as UTF-8 (no `\u` for BMP/astral printable chars).
- Numbers: integers only in the Evidence_Payload (counts, offsets, timeouts as integer seconds); no floats are serialized in the Evidence_Payload — the Adequacy_Ratio is stored as an object `{"killed": k, "conclusive": n}` or the string `"N/A"`, never as a float, which removes float-formatting ambiguity.
- Lists: elements in the deterministic order documented per field (e.g. Planned_Mutant_Inventory by the mutation ordering key; node IDs lexicographic).
- Parsing: duplicate object keys, lone surrogates, non-integer numbers, and integers outside ±(2^53 − 1) are rejected.

The `Report_Serializer` serializes every Report to Canonical_JSON (11.1) and parses valid Canonical_JSON back to a Report (11.4); malformed input, duplicate keys, missing/unknown fields at any nesting level, an Evidence_Hash mismatch, or an invariant violation → error naming the field path and reason (11.5). Round-trip: serialize→parse→serialize is byte-identical (11.6). Reports larger than 5 MiB (provisional) are not produced; the Run fails with `report_too_large`.

### Run orchestration (`run.py`)

One Run: check platform → set `run_deadline_at = start + Run_Deadline` → validate Fixture (1.4, re-verify digests) → collect Claims for both Scenarios (bounded subprocesses) → generate the single Planned_Mutant_Inventory (shared by both Scenarios) and check Mutant_ID uniqueness → for each Scenario and each non-empty Claim run Baseline_Validation (2 samples) before any Mutant/Challenge (7.1); if Baseline_Outcome ≠ `PASS`, keep all planned Mutants and the challenge and record `NOT_RUN`/`EMPTY_CLAIM` as specified (7.4, 4.5, 10.12) → otherwise execute each associated Mutant and the Controlled_Challenge → classify → aggregate → serialize. The engine itself enforces the Run_Deadline for both CLI and Backend Runs (D05): each subprocess uses the effective timeout, and once the budget is spent every remaining item is recorded `NOT_RUN` with reason "run deadline exceeded" and the Report is returned with `run_status: "failed"` (15.5). The engine returns only after every subprocess it started has been reaped, or after `termination_failed` (see Test_Runner).

### CLI (`cli/`)

`ghostproof run <fixture_id> --out <path>` executes a Run via the engine and writes the Canonical_JSON Report to the output path (12.1); unknown Fixture_ID → non-zero exit + list of valid IDs (12.2). `ghostproof compare <reportA> <reportB>` parses both Reports (verifying Evidence_Hash and invariants), compares Evidence_Payloads, ignores Run_Metadata, prints `not comparable` when the Comparable_Inputs differ, otherwise `identical` or `different`, and lists each differing field path (12.3). If either Report fails to parse, `compare` prints the parse error and exits with code 2 without a verdict, which also fails CI (13.3). Exit codes: `run` 0 completed, 1 Run failed (a Report is still written when one exists), 2 usage error or unknown Fixture_ID; `compare` 0 identical, 1 different or not comparable, 2 invalid input. The CLI accepts Fixtures only by bundled Fixture_ID and no other path/parameter except the output path (12.6), and uses the same engine code path as the Backend (12.4).

### Backend (`backend/app.py`) and Run_Controller

**Modules.** `ghostproof/backend/controller.py` holds the Run_Controller (no web-framework import, so it is testable alone) and `ghostproof/backend/app.py` holds the FastAPI app. A `termination_failed` Run keeps its slot until `runner.poll_unreaped()` reports that every child that survived SIGKILL has exited; a reaper thread checks it. Startup removes stale `gp-*` directories under the system temp directory. The deployed start command, health path and build command are in `render.yaml` (the build uses `pip install --no-compile` and package data carries the Fixture manifest).

**Single-worker, single-active-Run.** The Backend runs as one process with one worker (`uvicorn ghostproof.backend.app:app --workers 1 --port $PORT`). The Run_Controller guards an `active_run` slot with a `threading.Lock`; the Run executes in one background worker thread so status polling stays responsive. No pending queue (15.3).

**Atomic admission (15.9).** Admission is compare-and-set under the lock: if `active_run is None`, set it and start exactly one Run returning id + `running` within ≤2 s (15.1); otherwise reject with HTTP 409, `busy` error code, and the active Run id (15.2). For any set of concurrent valid requests received while idle, exactly one wins (atomic admission property).

**Slot release (D05).** The worker thread calls the engine inside `try/finally`. The `finally` block stores the terminal state and Report (if any) and clears `active_run` under the lock after success, failure, or deadline. Because the engine returns only after its subprocesses are reaped, the slot is never released while an Execution is still running. In the `termination_failed` case the Run is marked `failed`, but the slot stays held and POST requests keep returning 409 until a background reaper observes the child's exit; only then is the slot cleared.

**Retention.** At most 5 terminal live Reports retained; a 6th reaching terminal state evicts the oldest (15.10); if the 25 MiB provisional size budget would be exceeded, evict oldest until it fits (15.11); an active Run is never evicted (15.12). State and Reports live only in process memory / temp storage (15.8).

**API endpoints (16.1), request/response schemas, error codes.**

| Method & path | Request | Success | Errors |
|---|---|---|---|
| `GET /api/v1/health` | — | 200 `{version, evaluated_source_revision}` (16.2) | — |
| `GET /api/v1/fixtures` | — | 200 list of `{fixture_id, title, description, requirement_ids}` sorted by id (16.3) | — |
| `GET /api/v1/fixtures/{fixture_id}` | path id | 200 `{requirements, symbol_associations, controlled_challenge_description, production_code_sources, scenario_test_sources}` (16.4). Source strings are the bundled files decoded as strict UTF-8 and serialized as JSON strings, so decoding the response returns the exact bytes (LF, CRLF, Unicode, with or without a trailing newline) (K3) | 404 unknown id (16.9) |
| `POST /api/v1/runs` | body `{"fixture_id": str}` exactly one field | 202 `{run_id, status:"running"}` (15.1) | 404 id not in allowlist (14.2); 422 extra field or bad Fixture_ID pattern (14.3); 409 `busy` (15.2) |
| `GET /api/v1/runs/{run_id}` | path id | 200 `{status, finished_executions, planned_executions, reason?}` (15.4,15.6) | 404 unknown/discarded (15.7); 422 bad id pattern (15.13) |
| `GET /api/v1/runs/{run_id}/report` | path id | 200 Canonical_JSON `application/json` download, Evidence_Source `live` (16.5) | 404 no report (15.7); 422 bad id pattern (15.13) |

Every failure returns a JSON error body `{error_code, message}` with a machine-readable code and human message (16.6). API error-code catalog: `not_found`, `validation_error`, `method_not_allowed` (HTTP 405 on a known path), `busy`, `run_deadline_exceeded`, `internal_error`; a failed Run's status additionally carries the engine's Run-level `error_code` (see the evidence error catalog) with its reason (15.6). The Backend accepts exactly one field (14.1), derives every path/argument/node-id/marker/timeout/env var from the release and bundled Fixture only (14.4), and exposes no endpoint accepting source/test code, uploads, repo URLs, paths, shell commands, marker expressions, or execution parameters (14.5). CORS allows only configured origins (16.8), documented as browser-only and not an authorization or execution-safety control (14.9). The OpenAPI document is generated from the FastAPI app at build time and committed as `contracts/openapi.json` (16.7); the deployed app sets `docs_url`, `redoc_url`, and `openapi_url` to `None` so only the six operations of 16.1 are served.

**Identifier patterns (resolved).** Fixture_ID: `^[a-z][a-z0-9_-]{1,63}$`. Run id: a UUIDv4 string, pattern `^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$`. Requirement id (within the Fixture): `^[A-Z]{2,8}-[0-9]{1,4}$` (e.g. `PAY-003`).

### Frontend (`frontend/`) — functional component and state design only

Visual theme, colors, typography, branding, animation, and detailed layout are **deferred to the separate "Forensic Laboratory" UI design phase** and are not decided here.

**Components (functional roles):** `App` (routing/shell), `FixtureList`, `FixtureDetail` (sources, requirements, associations), `RunController` (start + poll), `ReportView` (per-requirement evidence table), `MutantDetail` (diff + per-Scenario Outcome/Phase_Results), `ScenarioComparison` (weak vs improved, mutant lists from 10.7/10.8), `ControlledChallengePanel` (separate, labeled), `ProvenanceAndLimitations`, `EvidenceSourceBadge`, `DownloadReportButton`, `LiveRegion`.

**State machine (availability + run states):**

```mermaid
stateDiagram-v2
  [*] --> starting
  starting --> live: health OK < 90s
  starting --> unavailable: no health in 90s
  unavailable --> starting: retry
  live --> busy: POST /runs -> 409
  live --> running: POST /runs -> running
  running --> report: status completed/failed+report
  running --> timeout: failed "run deadline exceeded"
  report --> incomplete: report has Incomplete_Analysis
  state recorded <<choice>>
  [*] --> recorded: no backend needed
```

Recorded evidence is always available with no Backend request (18.1) and is shown only with Evidence_Source `recorded` under a persistent "Recorded evidence" label with recording timestamp, environment label, and Evaluated_Source_Revision (18.2, 18.4); it is never presented as a live Run. Live Reports show a persistent "Live run" label with Run id + start timestamp (18.3). The Frontend validates every Report against the Report contract, including the Evidence_Hash recomputation and the accounting invariants, before display (17.10); on failure it shows a read-failure message and no partial results (17.11). It polls at 1–5 s while `running` and shows finished/planned counts (17.3), renders per-requirement evidence (17.4), mutant diffs (17.5), the weak-vs-improved comparison (17.6), the separated Controlled_Challenge section (17.7), Release_Provenance, Comparable_Inputs, and Limitations_Statement (17.8), and a Canonical_JSON download control (17.9). Availability/error states: backend-starting (18.6), unavailable+retry (18.7), busy+retry (18.8), timeout (18.9), incomplete-result identifying each affected (Scenario, Requirement) (18.10), and HTTP 4xx/5xx surfacing status+message (18.11). Accessibility targets WCAG 2.2 AA (documented as a target, not certified, 17.16): keyboard-operable controls, text-not-color-only status (17.12), accessible live region for state changes (17.13), visible focus indicator (17.14), and 4.5:1 / 3:1 contrast (17.15) — contrast/visual specifics finalized in the UI phase.

**Build/deploy.** Vite builds static files served by Cloudflare Pages with no server runtime (20.1); the Backend base URL comes from build-time config (20.2). The Backend runs as one Python 3.12 web process binding `PORT` (20.3), its artifact includes all bundled Fixtures (20.4); Cloudflare Pages and Render config live in files separate from application code (20.5); only zero-cost tiers, no database/auth/paid runtime AI (20.6).

### Feasibility Gates (`docs/feasibility/`)

**Gate A (first milestone, before core feature work beyond the probe, 19.1, 19.3).** A documented, repeatable procedure + recorded results probing hosted execution: Frontend public reachability, FastAPI deploy, Python 3.12 availability, a passing pytest subprocess, a failing pytest subprocess, Execution_Timeout enforcement, temp-dir create/cleanup, probe peak memory and elapsed time, CORS config, and zero-cost eligibility (19.2). It needs neither the full engine nor the full Run nor the full hibernation wait (19.3). Peak memory of the probe (A8) is accepted from either the host dashboard or the cgroup v2 evidence described under *Aggregate memory evidence* below (19.5).

**Aggregate memory evidence (19.5, amends Gate A row A8 and Gate B).** `probe/cgroup_memory.py` (standard library only, read-only) resolves the cgroup that contains the server from `/proc/self/mountinfo` (the `cgroup2` mount and its root) and `/proc/self/cgroup` (the `0::` line). It rejects relative, `..`, deleted and symlink-escaping paths, then reads only `memory.current`, `memory.peak`, `memory.max`, `memory.events` and `cgroup.procs` in that directory. Files are opened read-only and no kernel counter is ever reset. The report keeps three values apart: `current` (instantaneous, read after the subprocess was reaped), `lifetime_peak` (`memory.peak`, whole-cgroup high-water mark since cgroup creation, includes page cache, never per request) and `sampled` (maximum `memory.current` seen by a 50 ms polling thread during one subprocess, a lower bound). Containment of the server and of the probe subprocess is checked by comparing `/proc/<pid>/cgroup` and by finding the pid in `cgroup.procs`. The response exposes only a 12-hex fingerprint of the cgroup path, never host paths. Evidence is "sufficient" only if both processes are contained, `memory.peak`, `memory.current` and `memory.events` are readable and consistent (peak not below current), `oom_kill` is 0, and the peak is below 450,000,000 bytes. Anything missing, inaccessible, malformed or unverified is reported with its status and makes the evidence insufficient. cgroup v1 is not supported and is reported as such. The legacy `memory` fields, including `aggregate_peak_memory_measured: false`, are unchanged; the cgroup data is an added `memory.cgroup` object. A human still decides each Gate row.

**Gate B (after engine + Backend API functional, before public release, 19.4).** Measures: complete reference Run duration, aggregate peak memory of Backend + pytest subprocesses, Report size, HTTP 409 rejection of a concurrent Run, Frontend/Backend release compatibility, and agreement of hosted vs CLI Evidence_Payload under `ghostproof compare` (19.5); plus Backend cold-start/recovery after hibernation or the reason it could not be measured (19.6). Aggregate peak memory may come from the host dashboard or from the cgroup v2 evidence below (19.5). It compares measured peak memory with the provisional 450 MB and measured Run duration with the 60 s target, recording them as single-deployment measurements, not benchmarks (19.7). If any Gate item fails, stop the affected implementation work and request a human deployment decision (19.8). When Gate B passes, record the validated Execution_Timeout, Run_Deadline, health wait, memory limit, and retention budget in the repo before using them as defaults (19.9). The Frontend stays reachable while the Backend sleeps (19.10, 18.x).

## Data Models

```python
# manifest.py
@dataclass(frozen=True)
class Requirement:
    id: str                            # ^[A-Z]{2,8}-[0-9]{1,4}$
    text: str

@dataclass(frozen=True)
class SymbolAssociation:
    requirement_id: str
    symbols: tuple[str, ...]           # "<relpath>::<dotted qualname>", e.g. "payment/retry.py::RetryPolicy.should_retry"

@dataclass(frozen=True)
class SourceModification:
    file: str                          # must be in production_files
    find: str                          # exact text, must occur exactly once
    replace: str

@dataclass(frozen=True)
class ControlledChallenge:
    challenge_id: str
    requirement_id: str
    description: str
    modification: SourceModification

@dataclass(frozen=True)
class ScenarioDecl:
    name: str                          # "weak" | "improved"
    test_files: tuple[str, ...]

@dataclass(frozen=True)
class Manifest:
    manifest_version: int              # 1
    fixture_id: str
    title: str
    description: str
    requirements: tuple[Requirement, ...]
    production_files: tuple[str, ...]
    symbol_associations: tuple[SymbolAssociation, ...]
    allowed_files: tuple[str, ...]     # includes the manifest path
    file_digests: dict[str, str]       # payload relpath -> sha256 (no manifest self-digest)
    scenarios: tuple[ScenarioDecl, ...]   # serialized as {"weak": {...}, "improved": {...}}
    controlled_challenges: tuple[ControlledChallenge, ...]

# mutation.py
@dataclass(frozen=True)
class Location:
    start_line: int
    start_col_byte: int                # UTF-8 byte offset within the line (as ast reports)
    end_line: int
    end_col_byte: int
    operator_index: int                # Compare operator position; -1 for other families

@dataclass(frozen=True)
class Mutant:
    mutant_id: str                     # "m1-" + 64 hex
    file: str
    qualified_symbol: str              # owner = innermost covering Associated_Symbol
    location: Location
    family: str                        # Comparison_Replacement | Boolean_Connector_Replacement | Boolean_Negation
    original_norm: str
    replacement_norm: str
    requirement_ids: tuple[str, ...]   # sorted union over the covering set
    mutant_source_sha256: str          # SHA-256 of the exact bytes of the complete mutated file (K2)
    diff: SourceDiff                   # first_line, original_lines, mutated_lines

# classify.py
BaselineOutcome = Literal["PASS","EMPTY_CLAIM","BASELINE_FAILED","UNSTABLE_BASELINE","NOT_RUN"]
Outcome = Literal["KILLED","SURVIVED","INVALID_MUTANT","TIMEOUT","INFRASTRUCTURE_ERROR",
                  "COLLECTION_ERROR","TEST_ERROR","EMPTY_CLAIM","NO_EXECUTED_TESTS",
                  "INCOMPLETE_EXECUTION","NOT_RUN"]

@dataclass(frozen=True)
class PhaseResult:
    node_id: str
    collection: str                    # passed|error
    setup: str                         # passed|error|skipped|none
    call: str                          # passed|failed|skipped|xfailed|xpassed|none
    teardown: str                      # passed|error|none
    error_code: str | None             # stable code; raw text lives in run_metadata.diagnostics

@dataclass(frozen=True)
class ExecutionResult:                 # stored at scenarios.<s>.requirements.<r>.(mutant|challenge)_results.<id>
    outcome: Outcome
    error_code: str | None
    reason: str | None                 # required for every Inconclusive_Outcome
    detail: dict                       # normalized: sorted node_ids, phases, exception type name
    phase_results: tuple[PhaseResult, ...]

# report.py
@dataclass(frozen=True)
class ComparableInputs:
    engine_version: str
    schema_version: str
    fixture_id: str
    manifest_digest: str
    file_digests: dict[str, str]
    operator_config: dict
    pytest_argv_template: tuple[str, ...]   # placeholders <PYTHON>, <DISPOSABLE>, <GHOSTPROOF_SRC>
    execution_config: dict             # execution_timeout_s, run_deadline_s (effective), baseline_sample_count,
                                       # env allowlist names+normalized values, trusted_ini_sha256, output limits
    runtime_versions: dict             # python "3.12", pytest, pluggy, iniconfig, packaging

@dataclass(frozen=True)
class RequirementEvidence:
    claim: tuple[str, ...]             # lexicographic
    baseline: dict                     # outcome, error_code, reason, detail, samples[phase_results]
    mutant_results: dict[str, ExecutionResult]      # keyed by mutant_id
    challenge_results: dict[str, ExecutionResult]   # keyed by challenge_id
    summary: dict                      # planned_mutants, counts (all 11 Outcomes),
                                       # adequacy {killed, conclusive} | "N/A", incomplete_analysis

@dataclass(frozen=True)
class EvidencePayload:
    schema_version: str                # SemVer, e.g. "1.0.0"
    comparable_inputs: ComparableInputs
    production_code_digest: str
    scenario_test_digests: dict[str, dict[str, str]]
    labels: dict[str, str]
    mutation: dict                     # inventory: tuple[Mutant, ...]; discards: counts + records
    controlled_challenges: tuple[dict, ...]
    scenarios: dict[str, dict[str, RequirementEvidence]]   # scenario -> requirement_id -> evidence
    comparisons: dict[str, dict[str, tuple[str, ...]]]     # requirement_id -> list name -> mutant_ids

@dataclass(frozen=True)
class RunMetadata:
    run_id: str
    evidence_source: Literal["live","recorded"]
    run_status: Literal["completed","failed"]
    failure: dict | None               # error_code + reason
    started_at: str
    finished_at: str
    durations: dict
    provenance: dict                   # evaluated_source_revision, python_version (full), os,
                                       # environment_label ("local" | "ci" | hosted label), deployment
    diagnostics: dict                  # scrubbed, bounded raw error text keyed by result path
    cleanup_failures: tuple[dict, ...]

@dataclass(frozen=True)
class Report:
    evidence_payload: EvidencePayload
    run_metadata: RunMetadata
    evidence_hash: str                 # sha256 of Canonical_JSON(evidence_payload), verified on parse
    limitations_statement: str
```

**Production_Code_Digest construction (resolved).** Collect all Production_Code file relpaths (from `production_files`), sort lexicographically by code point; for each, form the line `"<relpath>\n<file_sha256_hex>\n"`; concatenate in sorted order; the Production_Code_Digest is the SHA-256 hex of that UTF-8 byte string. Deterministic and independent of filesystem order.

**Report schema versioning.** `schema_version` is SemVer inside the Evidence_Payload. The Backend `/health` and each Report expose the engine version; the Frontend validates `schema_version` major against the contract it bundles and refuses display on mismatch (17.10/17.11). CI compares Evidence_Payloads of the same major version.

**Limitations_Statement (fixed text).** States that GhostProof measures fault detection by the claimed tests; does not prove correctness or complete requirement satisfaction; does not infer line coverage; does not classify equivalent mutants; reports one synthetic experiment; and that integrity checks and evidence hashes detect change relative to reviewed inputs without establishing authenticity. Baseline "stability sampling" text notes passing samples do not prove freedom from flakiness (7.5).


## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

These properties cover the pure-logic core of the Verification_Engine (manifest/report serialization, mutation, baseline and outcome classification, aggregation, and admission). Each is a correctness invariant that must be tested, but not every one needs a Hypothesis test: the Testing Strategy assigns each property either a property-based test or a focused parameterized, integration, or concurrency test. Infrastructure, UI rendering, hosted gates, and build/deploy criteria are verified by integration, component, smoke, and documented-procedure tests instead.

### Property 1: Allowed_Files bidirectional membership

*For all* bundled fixture directories and declared Allowed_Files lists, the Fixture_Registry accepts the Fixture only when the set of files present equals the set of Allowed_Files entries and Allowed_Files is exactly partitioned into the manifest path, the production files, and each Scenario's test files, and otherwise excludes it with a recorded reason.

**Validates: Requirements 1.2, 2.6**

### Property 2: File_Digest verification

*For all* Payload_File byte contents and declared File_Digests, the Fixture_Registry accepts only when every file's SHA-256 equals its declared digest, and otherwise excludes with the path and reason.

**Validates: Requirements 1.3, 1.4**

### Property 3: Path-escaping exclusion

*For all* Allowed_Files entries, if an entry is absolute, contains a `..` segment, or resolves outside the Fixture_Root, the Fixture_Registry excludes the Fixture and records the reason "path outside fixture root".

**Validates: Requirements 1.9**

### Property 4: Scenario sameness

*For all* Fixtures, the Fixture_Registry accepts only when both Scenarios share the same Production_Code_Digest, the same Symbol_Associations, and the same Controlled_Challenges, and otherwise excludes the Fixture.

**Validates: Requirements 2.2, 2.3**

### Property 5: Manifest round-trip

*For all* valid Manifest objects, printing with the Manifest_Printer and then parsing with the Manifest_Parser produces a Manifest object equal to the original.

**Validates: Requirements 3.5, 3.6**

### Property 6: Manifest strict parsing

*For all* manifests obtained by corrupting a valid manifest (malforming JSON, duplicating an object key, dropping a required field, adding an unknown field at any nesting level, giving a nested field the wrong type, duplicating an identifier, referencing an undeclared requirement, or declaring a digest for the manifest itself), the Manifest_Parser returns an error that names the offending field or location and the reason.

**Validates: Requirements 3.2, 3.3, 3.4, 3.7**

### Property 7: Claim node IDs are ordered

*For all* Scenarios, the Marker_Collector records each Claim's node IDs in lexicographic order.

**Validates: Requirements 4.2**

### Property 8: Malformed or undeclared markers fail the Run

*For all* Requirement_Markers that are undeclared, have no argument, have more than one argument, have a non-string argument, or have any keyword argument, the Marker_Collector fails the Run with the corresponding reason and the node ID.

**Validates: Requirements 4.3, 4.4**

### Property 9: Mutation scope confinement

*For all* Production_Code and Symbol_Associations, every generated Mutant's mutated location lies inside an Associated_Symbol's eligible region, no mutation is applied outside every Associated_Symbol, each location and logical operation yields exactly one Mutant, that Mutant's owner is the innermost covering symbol, and its requirements are the union over the covering set.

**Validates: Requirements 5.2, 5.3, 5.13**

### Property 10: Mutation determinism and ordering

*For all* Production_Code inputs, generating Mutants twice produces identical ordered lists of Mutant_IDs and byte-identical Mutant source text, ordered by relative file path, then source location, then family name, then normalized replacement expression.

**Validates: Requirements 5.4, 5.5**

### Property 11: Single localized, byte-preserving mutation

*For all* generated Mutants, including sources with non-ASCII text, CRLF or CR line endings, comments, and multiline expressions, exactly one logical mutation operation is applied: the mutated file parses to the original AST with only the selected node changed, and the Mutant bytes equal the original bytes outside the selected expression's byte range.

**Validates: Requirements 5.6, 5.9**

### Property 12: Comparison mapping exactness

*For all* `ast.Compare` nodes in Associated_Symbols, Comparison_Replacement mutates operators only by the mapping `==`↔`!=`, `<`↔`<=`, `>`↔`>=`, and never mutates `is`, `is not`, `in`, or `not in`.

**Validates: Requirements 5.11**

### Property 13: No-op discard accounting

*For all* Production_Code, any transformation that is a no-op, whose operator cannot be located, or whose structure check fails is absent from the Planned_Mutant_Inventory and appears in the discard record with its reason, and the per-reason counts equal the records.

**Validates: Requirements 5.8**

### Property 14: Mutant_ID test-independence and uniqueness

*For all* pairs of Fixtures that differ only in Scenario test files, the Mutation_Engine produces identical Planned_Mutant_Inventories with identical ordered Mutant_IDs and byte-identical Mutant source text; and for all generated inventories, Mutant_IDs are pairwise distinct (each position of a chained comparison has its own ID), with any duplicate derivation record or ID failing the Run with `mutant_id_collision`.

**Validates: Requirements 5.14, 5.15, 2.4**

### Property 15: Controlled_Challenge exclusion

*For all* Reports, Controlled_Challenge outcomes are excluded from every Adequacy_Ratio and from every generated-Mutant Outcome count, and appear only in the separate "predeclared controlled challenge" section.

**Validates: Requirements 6.3, 6.4**

### Property 16: Baseline classification

*For all* sets of Baseline_Validation samples for one Claim, the Outcome_Classifier assigns `PASS` only when all samples are consistent and every node ID passed every phase with no skip/xfail/xpass, `BASELINE_FAILED` when samples are consistent but any shows a fault, `UNSTABLE_BASELINE` when samples differ, `EMPTY_CLAIM` when the Claim is empty, and `NOT_RUN` when a sample was not completed because of the Run_Deadline or a Run stop.

**Validates: Requirements 7.2, 7.3, 7.7, 4.5**

### Property 17: Exclusion propagation to Mutants and the Controlled_Challenge

*For all* (Scenario, Fixture_Requirement) pairs with a non-`PASS` Baseline_Outcome, every associated planned Mutant and the Controlled_Challenge targeting that requirement are kept in the Report and none is executed; their Outcome is `EMPTY_CLAIM` for an empty Claim, `NOT_RUN` with the Baseline_Outcome as reason for `BASELINE_FAILED` or `UNSTABLE_BASELINE`, and `NOT_RUN` with reason "run deadline exceeded" for a baseline `NOT_RUN`.

**Validates: Requirements 4.5, 7.4, 10.12, 15.5**

### Property 18: Pre-launch digest gate

*For all* Disposable_Copies whose Production_Code digest does not equal the expected digest, the Test_Runner records `INFRASTRUCTURE_ERROR` with reason "code digest mismatch" and launches no pytest subprocess.

**Validates: Requirements 8.5, 8.6**

### Property 19: Conservative KILLED/SURVIVED gating (no false kills)

*For all* sets of Phase_Results, process exit statuses, and completion records, the Outcome_Classifier records `KILLED` only when the executed node IDs equal the Claim node IDs, every phase result is valid, there is no setup/teardown error and no skip/xfail/xpass, no condition at Outcome_Precedence levels 1–8 applies, at least one node ID failed the call phase, and the completion record and process exit status are both 1; and records `SURVIVED` only when every node ID collected, passed setup, call, and teardown with no skip/xfail/xpass and the completion record and process exit status are both 0.

**Validates: Requirements 9.3, 9.4, 9.9**

### Property 20: Outcome precedence and override

*For all* sets of Phase_Results in which a condition at Outcome_Precedence levels 1–8 applies, the Outcome_Classifier records the Outcome of the first applicable level and never records `KILLED`, including when a call-phase failure is also present together with a teardown error or a skipped node ID.

**Validates: Requirements 9.10, 9.13, 9.14, 9.15**

### Property 21: Classification totality, reconciliation, and fallback

*For all* sets of Phase_Results, Test_Runner statuses, process exit statuses, and completion records (including missing, duplicated, or contradictory records and unexpected exit statuses), the Outcome_Classifier assigns exactly one Outcome from the Outcome value set, any state inconsistent with the reconciliation table or unmatched by the precedence levels is an `INFRASTRUCTURE_ERROR` and never `KILLED` or `SURVIVED`, and baseline inputs map to exactly one Baseline_Outcome from the Baseline_Outcome value set.

**Validates: Requirements 9.2, 9.11, 9.12, 9.16**

### Property 22: Adequacy_Ratio definition

*For all* multisets of generated-Mutant Outcomes, the Adequacy_Ratio equals the count of `KILLED` divided by the count of `KILLED` plus `SURVIVED`, and is `N/A` exactly when that denominator is zero.

**Validates: Requirements 10.1, 10.2**

### Property 23: Outcome-count invariant

*For all* Reports and each (Scenario, Fixture_Requirement) pair, the `mutant_results` keys equal exactly the planned Mutants associated with that Fixture_Requirement, the generated-Mutant Outcome counts (including `NOT_RUN` and `EMPTY_CLAIM`) equal the tally of those results and sum to their number, `incomplete_analysis` is true exactly when any Mutant or Controlled_Challenge result for the pair is inconclusive, and Controlled_Challenge Outcomes are counted separately.

**Validates: Requirements 10.4, 10.5, 6.4**

### Property 24: Report round-trip

*For all* valid Report objects, serializing to Canonical_JSON, parsing, and serializing again produces byte-identical Canonical_JSON.

**Validates: Requirements 11.1, 11.6**

### Property 25: Report strict parsing and hash verification

*For all* Report documents obtained by corrupting a valid Report (malforming, duplicating an object key, dropping a required field, adding an unknown field, changing any Evidence_Payload value without updating the Evidence_Hash, or breaking an accounting invariant), the Report_Serializer returns an error that names the field and the reason.

**Validates: Requirements 11.3, 11.5**

### Property 26: Evidence_Hash reproducibility of the bundled Fixture

*For any* two Runs of the bundled reviewed Fixture with identical Comparable_Inputs under matching conditions whose Reports contain no `TIMEOUT`, `INFRASTRUCTURE_ERROR`, or `NOT_RUN` Outcome and no `UNSTABLE_BASELINE` or `NOT_RUN` Baseline_Outcome have byte-identical Evidence_Payloads and equal Evidence_Hashes. This is verified by repeated execution, not by random generation.

**Validates: Requirements 11.7**

### Property 27: Evidence normalization

*For all* pytest argument arrays, environment values, and Execution error details added to the Evidence_Payload, every Disposable_Copy path, interpreter path, and GhostProof source path is replaced by its fixed placeholder, no raw path or traceback text remains in the Evidence_Payload, and every result carries an error code from the fixed catalog or null.

**Validates: Requirements 11.9, 8.10**

### Property 28: Atomic single-run admission

*For all* sets of concurrent valid Run requests received while no Run is active, the Run_Controller starts exactly one Run and rejects every other request in the set with HTTP 409 and the active Run identifier.

**Validates: Requirements 15.9, 15.1, 15.2**

### Property 29: Terminal-report retention bound

*For all* sequences of Runs reaching a terminal state, the Run_Controller retains at most five terminal live Reports within the size budget, evicts the oldest first, never evicts an active Run's state, and clears the active slot only after the engine call has returned.

**Validates: Requirements 15.10, 15.11, 15.12**

## Error Handling

- **Fixture exclusion is non-fatal to the process, recorded with reason.** Every integrity, path-escape, symlink, Symbol_Association, and Scenario-mismatch failure excludes the Fixture and records Fixture_ID, path, and reason; the registry continues (Requirements 1.5, 1.6, 1.9, 1.10, 2.3, 2.6).
- **Manifest and Report parsing return typed errors**, never partial objects, naming the field/location and reason (3.2–3.4, 3.7, 11.5). Duplicate JSON keys, Evidence_Hash mismatches, and accounting-invariant violations are parse errors. The Frontend treats a structurally invalid Report as unreadable and shows no partial results (17.11).
- **Run-fatal errors** (undeclared/malformed marker, baseline collection error, collection timeout, `mutant_id_collision`, `unsupported_platform`, `report_too_large`) stop the Run with a stable error code, a specific reason, and identifying node ID / Scenario / normalized detail (4.3, 4.4, 4.6).
- **Execution faults map to Inconclusive Outcomes by reconciliation and precedence**, never to `KILLED` or `SURVIVED`: `INVALID_MUTANT`, `TIMEOUT`, `INFRASTRUCTURE_ERROR` (launch/signal/digest/invalid-report/unexpected exit status/output limit/unrecognized state), `COLLECTION_ERROR`, `TEST_ERROR`, `NO_EXECUTED_TESTS`, `INCOMPLETE_EXECUTION` (Requirement 9). Controlled_Challenge application failure → `INFRASTRUCTURE_ERROR` with `challenge_apply_failed` (6.5).
- **Timeouts and Run_Deadline**: a per-Execution timeout kills the process group and records `TIMEOUT` (8.7); the engine enforces the Run_Deadline for CLI and Backend Runs, and exceeding it stops the Run, marks it `failed` with reason "run deadline exceeded", and records remaining and interrupted planned items `NOT_RUN` with that reason while keeping the full inventory (15.5).
- **Termination failure**: if a child is not reaped within the grace period, the Run stops with `termination_failed`, remaining items are `NOT_RUN` "run stopped", and the Backend keeps the active slot held (409 `busy`) until the reaper observes the exit.
- **Resource cleanup** runs in `try/finally` with one retry: every Disposable_Copy deletion is attempted even on failure (8.8); a failed deletion is reported in `run_metadata.cleanup_failures` and CLI stderr without changing Outcomes; inability to create/launch/read → `INFRASTRUCTURE_ERROR` (8.9).
- **API errors** return `{error_code, message}` with the catalog codes and correct HTTP status (404/422/409/500) (16.6); unknown/discarded Run ids and unknown Fixture ids → 404 (15.7, 16.9); malformed ids → 422 (14.3, 15.13).
- **Determinism is defensive**: non-reproducible conditions (timeouts, infra errors, not-run, unstable baselines) are explicitly documented as not guaranteeing identical Outcomes (11.13), and reproducibility is claimed only for the bundled reviewed Fixture under matching Comparable_Inputs (11.7).

## Testing Strategy

**Approach (D06).** Every correctness property and acceptance criterion keeps a test, but the technique is chosen per property. Hypothesis is used where random inputs find bugs that a handful of examples would miss; focused parameterized, integration, and concurrency tests cover the rest. Component tests cover the Frontend and documented procedures cover the feasibility gates.

**Property-based tests (Hypothesis, priority set).**

| Area | Properties |
|---|---|
| Serialization round-trips | 5 (manifest), 24 (report) |
| Mutation determinism, localization, ID independence and uniqueness | 10, 11, 14 (with 9, 12, 13 checked inside the same generated-source tests where convenient) |
| Classifier precedence, conservative gating, totality and reconciliation | 19, 20, 21 |
| Outcome accounting | 22, 23 |

- Generators stay small: Manifest and Report objects with a few requirements and Mutants; generated Python functions containing comparisons (including chains and ineligible operators), `and`/`or` mixtures, `not`, `if`/`while`/ternary/comprehension predicates, with random non-ASCII identifiers and string literals, random LF/CRLF/CR line endings, comments, and line breaks inside parentheses; classifier inputs as random phase-record sets, exit statuses, completion-record presence, and runner statuses.
- Hypothesis's default example count is acceptable; no fixed iteration count is mandated. A test may raise `max_examples` where a property is cheap and the input space is large.
- Hypothesis is a development-only dependency (in the dev requirements, not the engine's runtime requirements), so 12.5 holds.
- Each property-based test carries a comment: **Feature: ghostproof-mvp, Property {number}: {property_text}**.

**Focused example and parameterized tests.** Properties 1–4, 6–8, 12, 13, 15–18, 25, and 27 are table-driven tests over a fixed list of cases (each corruption kind, each marker shape, each baseline sample combination, each exclusion kind). Required mutation cases from the Mutation_Engine section are explicit examples even when also covered by generators.

**Integration tests against the pinned pytest.** The plugin and reconciliation table are checked with real subprocesses on small generated test files: pass, call failure, setup error, teardown error, skip in setup and call, xfail, xpass, collection error in an imported module, a Claim node ID that does not exist, no tests collected, `pytest.exit`, and a test that calls `os._exit`. Each must produce the row and Outcome the table specifies, and none of the abnormal cases may produce `KILLED` or `SURVIVED`. Further integration tests cover the effective timeout and process-group termination (a test that spawns a sleeping child), output caps, cleanup failure reporting, marker collection with only the selected Scenario's files present, and `--noconftest`/`-c` isolation (a stray `conftest.py` or `pytest.ini` in a Fixture has no effect).

**Concurrency tests.** Property 28: threads released by a barrier submit concurrent POSTs to the Run_Controller and through the FastAPI test client; exactly one returns 202 and the rest 409 with the active Run id. Property 29: sequence tests over admission, completion, failure, and eviction, including slot release only after the engine call returns and the held slot after `termination_failed`.

**Reproducibility tests.** Property 26 is checked by running the bundled Fixture twice through the CLI and comparing with `ghostproof compare`, by the CI_Workflow comparison against the committed Recorded_Report (13.2, 13.3), and by Gate B's hosted-versus-CLI comparison. A test asserts Run_Metadata-only differences compare `identical` (13.6) and that a Report with an edited payload is rejected on parse.

**Not covered by PBT (and why):**
- **Backend API surface and status codes (16.1–16.9, 14.x):** FastAPI wiring and HTTP status mapping do not vary meaningfully with random input; integration tests with the FastAPI test client, 1–3 examples per endpoint including 404/422/409, and a check that `/docs` and `/openapi.json` are not served.
- **Symlink escaping (1.10) and Disposable_Copy cleanup (8.8):** filesystem side effects; targeted example tests.
- **Frontend rendering and availability states (17.x, 18.x):** component/snapshot tests for each state (starting, live, busy, unavailable, running, report, timeout, incomplete, recorded) and for Report validation, including hash mismatch; visual theme is out of scope (deferred UI phase).
- **Feasibility gates (19.x):** documented, repeatable procedures with recorded measured values.
- **Build/deploy (20.x):** build-output and single-process smoke checks; config-file presence and separation.
- **Acceptance demonstration targets (21.1–21.3):** verified by the reference Run's measured Report (baseline `PASS`; the expected weak-vs-improved `SURVIVED`→`KILLED` difference for at least one Mutant and for the Controlled_Challenge). If a target is missed, the Fixture is revised through human review; the measured Report is never altered.

## Revision notes (technical design corrections D01–D06)

- **D01:** byte-offset source splicing with `bytes.splitlines`, `tokenize`-based operator location, structural AST verification with a parenthesized retry, innermost-owner rule for nested and overlapping symbols, operator index in the Mutant_ID, full-length IDs with duplicate detection.
- **D02:** plugin records collection inventory, phases, and a session-completion record; only the selected Scenario's files are copied; `sys.executable`; `-c` trusted ini and `--noconftest`; keyword-argument marker validation; exit-status reconciliation table; explicit fallback; EMPTY_CLAIM and NOT_RUN applied to the Controlled_Challenge.
- **D03:** normalized argv and environment values; Comparable_Inputs extended and moved into the Evidence_Payload; Evidence_Hash verified on parse and compare; stable error codes with raw text only in Run_Metadata; reproducibility scoped to the bundled Fixture; Release_Provenance kept in Run_Metadata.
- **D04:** nested string-keyed results; complete manifest contract with production files, title, and description; duplicate-key and duplicate-identifier rejection; full report contract with parse-time invariants.
- **D05:** bounds on collection subprocesses, output, records, and Reports; engine-enforced Run_Deadline with effective per-subprocess timeouts; slot released in `finally` only after the engine returns; bounded cleanup with failure reporting; Linux and macOS only.
- **D06:** technique chosen per property; Hypothesis limited to the priority set, development-only, with no mandated iteration count.
- **Reference corrections:** 16.10/16.11 → 17.10/17.11 (three places); Property 6 adds 3.7; Property 9 adds 5.3; Property 20 adds 9.14, 9.15; Property 14 drops the incorrect claim that Mutant_IDs survive cosmetic spacing changes; the claim that `ast` columns are code-point offsets is corrected to UTF-8 byte offsets; API 422 references split into 14.3 (body) and 15.13 (Run id path); OpenAPI publication reconciled with 16.1.

## Open items (carried from requirements, not resolved by measurement here)

1. **Provisional numeric limits** (Execution_Timeout 30 s, Run_Deadline 10 min upper bound, memory 450 MB, Run-start ≤2 s, health wait 90 s, poll 1–5 s, output caps, 5 MiB Report cap, and the proposed 25 MiB report retention budget) are confirmed as MVP defaults but remain provisional; Feasibility_Gate_A and Feasibility_Gate_B replace them with measured values recorded in the repo before they become committed configuration defaults (Requirement 19.9). No measured results are invented here.
2. **Outcome for baseline-blocked Mutants** is confirmed as `NOT_RUN` (with the Baseline_Outcome as reason) for `BASELINE_FAILED`/`UNSTABLE_BASELINE` pairs and `EMPTY_CLAIM` for empty Claims, applied equally to the Controlled_Challenge, matching the requirements. This resolves the second human-approval item as proposed; a future change to dedicated Outcome codes would require human approval.
3. **Baseline `NOT_RUN`** was added to the Baseline_Outcome value set in requirements.md so that a pair whose baseline is cut off by the engine-enforced Run_Deadline has a truthful Baseline_Outcome. Please confirm during design review.
