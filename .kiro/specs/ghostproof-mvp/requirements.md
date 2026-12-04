# Requirements Document

## Introduction

GhostProof is a requirement-associated test-adequacy verification tool for AI-generated software. It measures, by experiment, whether the tests that claim to verify a requirement detect controlled faults injected into the implementation of that requirement. GhostProof does not prove software correctness or complete requirement satisfaction. Positioning: "Trust evidence, not green checkmarks."

The MVP evaluates one newly created synthetic payment-retry Fixture. The Fixture contains one copy of production code and two Scenarios, Weak and Improved, that differ only in declared test files. Tests declare which requirement they verify with a pytest marker such as `@pytest.mark.req("PAY-003")`. GhostProof collects those markers into exact pytest node IDs, validates a baseline on unmodified code, generates deterministic AST Mutants inside the code symbols associated with each requirement, runs a separately labeled predeclared Controlled_Challenge, classifies every execution by pytest phase, and writes a canonical JSON Report that separates a deterministic Evidence_Payload (measured outcomes, exclusions, and input identities) from volatile Run_Metadata (timestamps, durations, run identifiers, and deployment details).

The MVP consists of a Verification_Engine (a Python library independent of any web framework), a local CLI, a FastAPI Backend, and a React and TypeScript Frontend built with Vite. Provisional hosting is Cloudflare Pages for the Frontend and Render Free for the Backend, conditional on two deployment feasibility gates and zero additional spending. All numeric limits in this document are provisional values to be validated by deployment feasibility testing. They are not proven capabilities. The project aims for a complete reference Run under 60 seconds; this is a design target, not an existing benchmark result, and the bounded maximum is set from measurement.

The public API and the local MVP CLI accept only bundled Fixture_IDs. Fixture integrity checks and evidence hashes detect changes relative to the human-reviewed inputs. They do not establish independent authenticity or correctness.

## Glossary

- **GhostProof**: The complete system: Verification_Engine, CLI, Backend, and Frontend.
- **Verification_Engine**: The Python 3.12 library that loads Fixtures, collects Claims, generates Mutants, executes tests, classifies outcomes, and produces Reports. The Verification_Engine has no dependency on FastAPI, React, or any hosting platform.
- **CLI**: The local command-line interface that runs the Verification_Engine on a bundled Fixture and writes a Report file.
- **Backend**: The FastAPI service that exposes the Verification_Engine through a JSON API.
- **Frontend**: The React and TypeScript single-page application, built with Vite, through which a Visitor views Fixtures, starts Runs, and reads Reports.
- **Visitor**: Any unauthenticated person using the Frontend.
- **Fixture**: A human-reviewed, bundled evaluation unit containing Production_Code, Weak and Improved test files, a Fixture_Manifest, and Controlled_Challenges.
- **Fixture_Registry**: The Verification_Engine component that discovers, validates, and serves bundled Fixtures by Fixture_ID.
- **Fixture_ID**: The unique identifier of a bundled Fixture declared in its Fixture_Manifest.
- **Fixture_Manifest**: The JSON file in a Fixture that declares the Fixture_ID, a title, a description, Fixture_Requirements, the Production_Code file paths, Symbol_Associations, Allowed_Files, the File_Digest of every Payload_File, Scenario test-file declarations, and Controlled_Challenges. The Fixture_Manifest lists itself in Allowed_Files, contains no digest of itself, and contains no Claims.
- **Manifest_Parser**: The component that reads Fixture_Manifest content into a Manifest object.
- **Manifest_Printer**: The component that formats a Manifest object into Fixture_Manifest content.
- **Fixture_Requirement**: A requirement of the Production_Code declared in the Fixture_Manifest with an identifier such as `PAY-003`.
- **Symbol_Association**: A Fixture_Manifest entry that associates a Fixture_Requirement with one or more qualified Python symbols (functions or methods) in the Production_Code.
- **Associated_Symbol**: A Production_Code symbol named in at least one Symbol_Association.
- **Fixture_Root**: The bundled directory that contains one Fixture's files.
- **Allowed_Files**: The complete list of file paths, relative to the Fixture_Root, permitted in a Fixture, including the Fixture_Manifest.
- **Payload_File**: Any file in Allowed_Files other than the Fixture_Manifest.
- **File_Digest**: The SHA-256 digest of one Payload_File's bytes, recorded in the Fixture_Manifest.
- **Manifest_Digest**: The SHA-256 digest of the Fixture_Manifest's bytes, computed by the Fixture_Registry at load time and recorded in the Report. The Manifest_Digest is never stored inside the Fixture_Manifest.
- **Production_Code_Digest**: A single SHA-256 digest computed over the relative paths and File_Digests of all Production_Code files in a deterministic order defined in design.md.
- **Production_Code**: The Python source files of a Fixture under test. Production_Code is identical for both Scenarios.
- **Scenario**: One of exactly two test configurations of a Fixture, `weak` or `improved`, each consisting of the shared Production_Code plus that Scenario's declared test files.
- **Requirement_Marker**: A pytest marker of the form `@pytest.mark.req("<Fixture_Requirement identifier>")` applied to a test.
- **Marker_Collector**: The component that runs pytest collection on a Scenario and maps each Requirement_Marker to exact pytest node IDs.
- **Claim**: The set of pytest node IDs in one Scenario that carry a Requirement_Marker for one Fixture_Requirement. A Claim states "these tests verify this requirement."
- **Mutation_Operator_Family**: One of three deterministic AST transformation families: Comparison_Replacement, Boolean_Connector_Replacement, and Boolean_Negation.
- **Comparison_Replacement**: The Mutation_Operator_Family that replaces one comparison operator in an `ast.Compare` node with its counterpart from the fixed mapping `==`↔`!=`, `<`↔`<=`, and `>`↔`>=`. Identity comparisons (`is`, `is not`) and membership comparisons (`in`, `not in`) are excluded unless added through human approval.
- **Boolean_Connector_Replacement**: The Mutation_Operator_Family that replaces `and` with `or`, or `or` with `and`, in one `ast.BoolOp` node.
- **Boolean_Negation**: The Mutation_Operator_Family that wraps one Conditional_Predicate in `not`, or removes the `not` from one existing `not` expression.
- **Conditional_Predicate**: The test expression of a conditional construct on the fixed list of supported node types defined in design.md (for example the test of an `if` statement or a `while` statement).
- **Mutation_Engine**: The component that parses Production_Code with the Python standard-library `ast` module and generates Mutants.
- **Mutant**: A copy of the Production_Code with exactly one logical mutation operation from one Mutation_Operator_Family applied at one selected source location inside an Associated_Symbol.
- **Mutant_ID**: A stable identifier for a Mutant derived from the Production_Code_Digest, the relative file path, the qualified symbol name, the source location, the Mutation_Operator_Family, and the normalized original and replacement expressions. A Mutant_ID does not depend on any Scenario test file.
- **Planned_Mutant_Inventory**: The ordered list of every generated Mutant for a Run, after discarding no-op transformations, with each Mutant's associated Fixture_Requirements. The Planned_Mutant_Inventory is identical for both Scenarios.
- **Controlled_Challenge**: A human-reviewed source modification declared in advance in the Fixture_Manifest, targeting one Fixture_Requirement, and labeled "predeclared controlled challenge". A Controlled_Challenge is not a generated Mutant.
- **Baseline_Validation**: Execution of a Claim's node IDs against unmodified Production_Code, repeated Baseline_Sample_Count times, before any Mutant or Controlled_Challenge execution for that Claim.
- **Baseline_Sample_Count**: The number of baseline repetitions per Claim. Value: 2. Any reduction requires human approval after feasibility measurements.
- **Baseline_Outcome**: The result of Baseline_Validation for one Scenario and Fixture_Requirement: `PASS`, `EMPTY_CLAIM`, `BASELINE_FAILED`, `UNSTABLE_BASELINE`, or `NOT_RUN` (Baseline_Validation not completed because of the Run_Deadline or the Run being stopped). Baseline_Outcomes form a value set separate from Outcomes.
- **Execution**: One bounded pytest subprocess that runs one Claim's node IDs against unmodified Production_Code (one baseline sample), one Mutant, or one Controlled_Challenge, in one Disposable_Copy.
- **Disposable_Copy**: A temporary directory containing a copy of the Production_Code and the declared test files of one Scenario, for one Execution or one Marker_Collector collection, deleted after it ends.
- **Test_Runner**: The component that prepares a Disposable_Copy, launches the pytest subprocess, enforces the Execution_Timeout, captures phase results, and cleans up.
- **Phase_Result**: The recorded outcome of one test node ID in each pytest phase: collection, setup, call, and teardown, including the skipped, xfailed, and xpassed states.
- **Outcome_Classifier**: The component that assigns one Baseline_Outcome to each Scenario and Fixture_Requirement pair and one Outcome to each generated Mutant and Controlled_Challenge per Scenario.
- **Outcome**: The result for one generated Mutant or Controlled_Challenge in one Scenario: one of `KILLED`, `SURVIVED`, `INVALID_MUTANT`, `TIMEOUT`, `INFRASTRUCTURE_ERROR`, `COLLECTION_ERROR`, `TEST_ERROR`, `EMPTY_CLAIM`, `NO_EXECUTED_TESTS`, `INCOMPLETE_EXECUTION`, or `NOT_RUN`.
- **NOT_RUN**: The Outcome of a planned Mutant or Controlled_Challenge that was not executed because of a non-`PASS` Baseline_Outcome other than `EMPTY_CLAIM`, the Run_Deadline, or the Run being stopped, recorded with the reason.
- **Outcome_Precedence**: The fixed order in which the Outcome_Classifier evaluates conditions, defined in Requirement 9.
- **Conclusive_Outcome**: `KILLED` or `SURVIVED`.
- **Inconclusive_Outcome**: Any Outcome other than a Conclusive_Outcome.
- **Adequacy_Ratio**: For one Scenario and one Fixture_Requirement, the count of `KILLED` generated Mutants divided by the count of `KILLED` plus `SURVIVED` generated Mutants.
- **Incomplete_Analysis**: The state of a Scenario and Fixture_Requirement pair for which at least one associated generated Mutant or Controlled_Challenge has an Inconclusive_Outcome, including `NOT_RUN` and `EMPTY_CLAIM`.
- **Run**: One evaluation of one Fixture across both Scenarios, producing one Report.
- **Run_Controller**: The Backend component that admits, tracks, and bounds Runs.
- **Report**: The canonical JSON document produced by a Run, containing the Evidence_Payload, the Run_Metadata, the Evidence_Hash, and the Limitations_Statement.
- **Report_Serializer**: The component that converts a Report to and from Canonical_JSON.
- **Canonical_JSON**: A JSON byte encoding defined by the GhostProof serialization contract published in the repository: UTF-8 text, lexicographically sorted object keys, no insignificant whitespace, documented number and string encoding, and list elements in documented deterministic order. GhostProof does not depend on an RFC 8785 implementation.
- **Evidence_Payload**: The deterministic experimental section of a Report: schema version, Comparable_Inputs, Production_Code_Digest, Scenario test-file digests, Claim node IDs, Baseline_Outcomes, the Planned_Mutant_Inventory with Mutant_IDs and Mutant source digests, normalized Phase_Results, Outcomes with stable error codes and normalized error details, exclusions with reasons, Controlled_Challenge results, and per-requirement results.
- **Run_Metadata**: The volatile section of a Report: Run identifier, Run status and failure reason, timestamps, execution durations, temporary paths, Evidence_Source, execution environment label, evaluated source revision, full Python version, operating system, diagnostic error text, cleanup failures, and deployment metadata.
- **Evidence_Hash**: The SHA-256 digest of the Canonical_JSON encoding of the Evidence_Payload. The Evidence_Hash is stored outside the Evidence_Payload. The Evidence_Hash identifies content; it does not prove authenticity or correctness.
- **Comparable_Inputs**: The GhostProof engine version, Report schema version, Fixture_ID, Manifest_Digest, File_Digests, Mutation_Operator_Family configuration, normalized pytest argument array, execution configuration (Execution_Timeout, effective Run_Deadline, Baseline_Sample_Count, environment-variable allowlist and values, trusted pytest configuration digest, and output limits), Python minor version, and installed versions of pytest and its runtime dependencies of a Run. Comparable_Inputs are recorded in the Evidence_Payload.
- **Evaluated_Source_Revision**: The Git commit SHA of the GhostProof source tree that produced a Report.
- **Release_Provenance**: The Run_Metadata fields that identify the release and environment that produced a Report: the Evaluated_Source_Revision, full Python version, operating system, execution environment label, and deployment metadata. Release_Provenance is kept separate from the Comparable_Inputs in the Evidence_Payload.
- **Evidence_Source**: A Run_Metadata field with the value `live` (produced by the current Backend process for a Visitor's Run) or `recorded` (a committed Report produced earlier).
- **Recorded_Report**: A Report committed to the repository and bundled with the Frontend as static evidence, with Evidence_Source `recorded`.
- **Fixture_Snapshot**: A JSON document generated with a Recorded_Report that carries the exact text of the Fixture_Manifest and of every Allowed_File of the reviewed Fixture, with the Fixture_ID, the Evaluated_Source_Revision, and the Manifest_Digest, File_Digests, and Production_Code_Digest, so the Frontend can show fixture source next to a Report. A Fixture_Snapshot is verified against the Report by digest comparison. It is an integrity aid and does not establish authenticity.
- **Limitations_Statement**: Fixed text in each Report and in the Frontend stating that GhostProof measures fault detection by the claimed tests, does not prove correctness or complete requirement satisfaction, does not infer line coverage, does not classify equivalent mutants, reports one synthetic experiment, and that integrity checks and evidence hashes detect changes relative to reviewed inputs without establishing authenticity.
- **Execution_Timeout**: The maximum wall-clock time for one Execution. Provisional value: 30 seconds.
- **Run_Deadline**: The maximum wall-clock time for one Run, enforced by the Verification_Engine for CLI and Backend Runs. Provisional value: 10 minutes, to be replaced by the bounded maximum measured in Feasibility_Gate_B.
- **Feasibility_Gate_A**: The initial hosted execution smoke test: a documented, repeatable procedure and its recorded results, run as the first implementation milestone.
- **Feasibility_Gate_B**: The full hosted acceptance test: a documented, repeatable procedure and its recorded results, run after the Verification_Engine and Backend API are functional.
- **CI_Workflow**: The GitHub Actions workflow that runs GhostProof's tests and the reference CLI Run.

## Requirements

### Requirement 1: Fixture Content and Integrity

**User Story:** As a fixture reviewer, I want each bundled fixture checked against its declared files and digests, so that GhostProof only evaluates the reviewed content.

#### Acceptance Criteria

1. THE Fixture_Registry SHALL load Fixtures only from the bundled fixture directory included in the GhostProof release.
2. WHEN the Fixture_Registry loads a Fixture, THE Fixture_Registry SHALL verify that every file in the Fixture directory appears in Allowed_Files and that every file in Allowed_Files exists.
3. WHEN the Fixture_Registry loads a Fixture, THE Fixture_Registry SHALL verify that the SHA-256 digest of every Payload_File equals the File_Digest declared in the Fixture_Manifest.
4. WHEN a Run starts, THE Verification_Engine SHALL repeat the Allowed_Files and File_Digest verification for the Fixture of that Run.
5. IF any Allowed_Files or File_Digest verification fails, THEN THE Fixture_Registry SHALL exclude the Fixture from the registry and record the Fixture_ID, the file path, and the reason.
6. IF a Symbol_Association names a file or qualified symbol that does not exist in the Production_Code, THEN THE Fixture_Registry SHALL exclude the Fixture and record the missing reference.
7. THE MVP release SHALL bundle exactly one Fixture: a newly created synthetic payment-retry Fixture.
8. WHEN the Fixture_Registry loads a Fixture, THE Fixture_Registry SHALL compute the Manifest_Digest from the Fixture_Manifest bytes and record the Manifest_Digest in the Comparable_Inputs of every Report for that Fixture.
9. IF an Allowed_Files entry is an absolute path, contains a `..` segment, or resolves outside the Fixture_Root, THEN THE Fixture_Registry SHALL exclude the Fixture and record the path and the reason "path outside fixture root".
10. IF a file or directory in the Fixture_Root is a symbolic link whose target resolves outside the Fixture_Root, THEN THE Fixture_Registry SHALL exclude the Fixture and record the path and the reason "symbolic link outside fixture root".
11. THE project documentation SHALL state that Fixture integrity checks detect changes relative to the human-reviewed inputs and do not establish independent authenticity of those inputs.

### Requirement 2: Scenario Difference Validation

**User Story:** As a Visitor, I want proof that the weak and improved scenarios differ only in their tests, so that any difference in results comes from the tests.

#### Acceptance Criteria

1. WHEN the Fixture_Registry loads a Fixture, THE Fixture_Registry SHALL verify that the Fixture declares exactly two Scenarios named `weak` and `improved`.
2. WHEN the Fixture_Registry loads a Fixture, THE Fixture_Registry SHALL verify that both Scenarios use Production_Code with the same Production_Code_Digest, the same Symbol_Associations, and the same Controlled_Challenges.
3. IF any file outside the declared Scenario test files differs between the `weak` and `improved` Scenarios, THEN THE Fixture_Registry SHALL exclude the Fixture and record each differing path.
4. WHEN a Run generates Mutants, THE Verification_Engine SHALL execute both Scenarios against the same Planned_Mutant_Inventory, with the same ordered list of Mutant_IDs and byte-identical Mutant source text.
5. THE Report SHALL include the File_Digests of the Production_Code, of each Scenario's test files, and the SHA-256 digest of each Mutant's source text.
6. IF the actual set of test files present for a Scenario differs from that Scenario's declared test files, THEN THE Fixture_Registry SHALL exclude the Fixture and record each missing or undeclared path.

### Requirement 3: Fixture Manifest Parsing and Printing

**User Story:** As a fixture author, I want the manifest parsed and validated exactly, so that requirements, associations, and challenges are interpreted as written.

#### Acceptance Criteria

1. WHEN well-formed JSON Fixture_Manifest content is provided, THE Manifest_Parser SHALL produce a Manifest object containing the Fixture_ID, title, description, Fixture_Requirements, Production_Code file paths, Symbol_Associations, Allowed_Files, File_Digests, Scenario test-file declarations, and Controlled_Challenges.
2. IF Fixture_Manifest content is malformed, omits a required field, or contains an unknown field, THEN THE Manifest_Parser SHALL return an error naming the field or location and the reason.
3. IF a Symbol_Association or Controlled_Challenge references a Fixture_Requirement identifier that the Fixture_Manifest does not declare, THEN THE Manifest_Parser SHALL return an error naming the undeclared identifier.
4. IF the Fixture_Manifest declares the same Fixture_Requirement identifier more than once, THEN THE Manifest_Parser SHALL return an error naming the duplicate identifier.
5. THE Manifest_Printer SHALL format any valid Manifest object into Fixture_Manifest content that the Manifest_Parser accepts.
6. FOR ALL valid Manifest objects, printing with the Manifest_Printer and then parsing with the Manifest_Parser SHALL produce a Manifest object equal to the original (round-trip property).
7. IF the Fixture_Manifest declares a File_Digest for the Fixture_Manifest's own path, THEN THE Manifest_Parser SHALL return an error with the reason "self-referential manifest digest".

### Requirement 4: Claim Collection from Requirement Markers

**User Story:** As a Visitor, I want claims taken from the tests themselves, so that GhostProof checks exactly the tests that say they verify each requirement.

#### Acceptance Criteria

1. WHEN a Run starts, THE Marker_Collector SHALL run pytest collection on each Scenario in a Disposable_Copy and record, for each Fixture_Requirement, the exact pytest node IDs that carry a Requirement_Marker for that Fixture_Requirement.
2. THE Marker_Collector SHALL record node IDs of each Claim in lexicographic order.
3. IF a Requirement_Marker names an identifier that the Fixture_Manifest does not declare, THEN THE Marker_Collector SHALL fail the Run with the reason "undeclared requirement marker" and the node ID.
4. IF a Requirement_Marker has no argument, more than one argument, a non-string argument, or any keyword argument, THEN THE Marker_Collector SHALL fail the Run with the reason "malformed requirement marker" and the node ID.
5. IF a Scenario contains no test carrying a Requirement_Marker for a declared Fixture_Requirement, THEN THE Outcome_Classifier SHALL record Baseline_Outcome `EMPTY_CLAIM` for that Scenario and Fixture_Requirement, record Outcome `EMPTY_CLAIM` for every planned Mutant associated with that Fixture_Requirement and for every Controlled_Challenge targeting that Fixture_Requirement in that Scenario, and execute no Mutants or Controlled_Challenge for that pair.
6. IF pytest collection of a Scenario on unmodified Production_Code reports a collection error, THEN THE Marker_Collector SHALL fail the Run with the reason "baseline collection error", the Scenario name, and the pytest error text.
7. THE Report SHALL list, for each Scenario and Fixture_Requirement, the Claim node IDs.

### Requirement 5: Deterministic AST Mutation

**User Story:** As a Visitor, I want mutants generated deterministically inside the code associated with each requirement, so that every run evaluates the same mutants.

#### Acceptance Criteria

1. THE Mutation_Engine SHALL apply only the Comparison_Replacement, Boolean_Connector_Replacement, and Boolean_Negation Mutation_Operator_Families.
2. WHEN the Mutation_Engine generates Mutants, THE Mutation_Engine SHALL apply each Mutation_Operator_Family to every eligible source location inside every Associated_Symbol of the Production_Code, and to no source location outside every Associated_Symbol.
3. WHEN the Mutation_Engine generates a Mutant, THE Mutation_Engine SHALL associate the Mutant with every Fixture_Requirement whose Symbol_Associations include the symbol containing the mutated source location.
4. THE Mutation_Engine SHALL order Mutants by relative file path, then source location, then Mutation_Operator_Family name, then normalized replacement expression.
5. FOR ALL Production_Code inputs, generating Mutants twice SHALL produce identical ordered lists of Mutant_IDs and byte-identical Mutant source text (determinism property).
6. FOR ALL generated Mutants, the Mutant SHALL apply exactly one logical mutation operation, and the Mutant source text SHALL differ from the unmodified Production_Code only within the source span of the selected expression.
7. IF a Mutant's source text fails to compile with the Python 3.12 `compile` function, THEN THE Outcome_Classifier SHALL record `INVALID_MUTANT` for that Mutant and execute no tests against that Mutant.
8. IF a transformation produces source text identical to the unmodified Production_Code, THEN THE Mutation_Engine SHALL discard the transformation and record the discard count in the Report.
9. WHEN the Mutation_Engine generates Mutants, THE Mutation_Engine SHALL leave the bundled Production_Code files byte-identical.
10. THE Report SHALL label generated Mutants as "requirement-associated" and SHALL omit any statement that a generated Mutant is specific to a single requirement.
11. WHEN the Comparison_Replacement family processes an `ast.Compare` node, THE Mutation_Engine SHALL replace operators only according to the mapping `==`↔`!=`, `<`↔`<=`, `>`↔`>=`, and SHALL leave `is`, `is not`, `in`, and `not in` operators unmutated.
12. WHEN the Boolean_Negation family processes an Associated_Symbol, THE Mutation_Engine SHALL generate one negation Mutant per Conditional_Predicate and one `not`-removal Mutant per existing `not` expression.
13. WHEN two or more Symbol_Associations cover the same source location, including overlapping or nested symbols, THE Mutation_Engine SHALL generate one Mutant per source location and logical operation and associate that Mutant with the union of the covering Fixture_Requirements.
14. THE Mutation_Engine SHALL derive each Mutant_ID only from the Production_Code_Digest, relative file path, qualified symbol name, source location, Mutation_Operator_Family, and normalized original and replacement expressions.
15. FOR ALL pairs of Fixtures that differ only in Scenario test files, the Mutation_Engine SHALL produce identical Planned_Mutant_Inventories with identical Mutant_IDs (test-independence property).

### Requirement 6: Predeclared Controlled Challenge

**User Story:** As a Visitor, I want one human-reviewed challenge reported separately from generated mutants, so that I can tell designed evidence from automatic evidence.

#### Acceptance Criteria

1. THE Fixture SHALL declare exactly one Controlled_Challenge in the Fixture_Manifest, with an identifier, a target Fixture_Requirement, a description, and the source modification.
2. WHEN a Run executes, THE Verification_Engine SHALL execute each Scenario's Claim for the target Fixture_Requirement against the Controlled_Challenge using the same Execution and classification rules as generated Mutants.
3. THE Report SHALL present Controlled_Challenge results in a section separate from generated Mutant results, labeled "predeclared controlled challenge".
4. THE Verification_Engine SHALL exclude Controlled_Challenge outcomes from every Adequacy_Ratio and from every generated-Mutant Outcome count.
5. IF applying the Controlled_Challenge source modification to the Production_Code fails, THEN THE Verification_Engine SHALL record `INFRASTRUCTURE_ERROR` for the Controlled_Challenge with the reason.
6. THE Controlled_Challenge CC-1 SHALL be a distinct predeclared modification that does not produce the same mutated Production_Code bytes as any generated Mutant in the Planned_Mutant_Inventory, and the Verification_Engine SHALL fail the Fixture review check with the reason "challenge duplicates a generated mutant" if it does.
7. THE human reviewer SHALL review and freeze CC-1 before any test asserting the acceptance targets of Requirement 21 is written, and a later change to CC-1 SHALL be a new human-reviewed Fixture revision.

### Requirement 7: Baseline Validation

**User Story:** As a Visitor, I want each claim's tests checked on unmodified code first, so that mutant results are not confused with tests that already fail.

#### Acceptance Criteria

1. WHEN a Run starts, THE Test_Runner SHALL execute each non-empty Claim against unmodified Production_Code Baseline_Sample_Count times before executing that Claim against any Mutant or Controlled_Challenge.
2. IF all Baseline_Validation samples of one Claim are consistent and any sample has a failed or errored test, a skipped, xfailed, or xpassed test, a missing node ID, a timeout, or an infrastructure failure, THEN THE Outcome_Classifier SHALL record Baseline_Outcome `BASELINE_FAILED` for that Scenario and Fixture_Requirement with the node IDs, phases, and reason involved.
3. IF Baseline_Validation samples of one Claim differ in selected node IDs, Phase_Results for any node ID, or Execution status, THEN THE Outcome_Classifier SHALL record Baseline_Outcome `UNSTABLE_BASELINE` for that Scenario and Fixture_Requirement with the differing node IDs.
4. IF a Scenario and Fixture_Requirement pair has Baseline_Outcome `BASELINE_FAILED` or `UNSTABLE_BASELINE`, THEN THE Verification_Engine SHALL execute no Mutants or Controlled_Challenge for that pair, SHALL keep every associated planned Mutant in the Report, and SHALL record Outcome `NOT_RUN` with the Baseline_Outcome as the reason for each associated Mutant and Controlled_Challenge.
5. THE Report SHALL describe Baseline_Validation as "stability sampling" and include the Limitations_Statement text that passing samples do not prove the tests are free of flakiness.
6. THE Report SHALL include each Baseline_Validation sample's Phase_Results.
7. WHEN every Baseline_Validation sample of one Claim executed exactly the Claim node IDs, every node ID passed collection, setup, call, and teardown without skip, xfail, or xpass, and all samples are consistent, THE Outcome_Classifier SHALL record Baseline_Outcome `PASS`.
8. THE Verification_Engine SHALL use a Baseline_Sample_Count of 2.

### Requirement 8: Bounded Test Execution

**User Story:** As the operator, I want every pytest execution bounded, isolated in a disposable copy, and run with fixed trusted settings, so that executions are repeatable and cannot be steered by input.

#### Acceptance Criteria

1. THE Test_Runner SHALL run each Execution in a separate subprocess inside a newly created Disposable_Copy.
2. THE Test_Runner SHALL launch pytest with a fixed argument array defined in the GhostProof release, containing the Claim node IDs collected by the Marker_Collector, with no shell interpretation.
3. THE Test_Runner SHALL run pytest with GhostProof's trusted pytest configuration, with third-party plugin autoloading disabled, with the pytest cache disabled, and with test-order randomization disabled.
4. THE Test_Runner SHALL pass the subprocess only the environment variables on a fixed allowlist defined in the GhostProof release.
5. WHEN the Test_Runner prepares a Disposable_Copy, THE Test_Runner SHALL verify that the SHA-256 digest of the Production_Code in the copy equals the expected digest for the unmodified code, Mutant, or Controlled_Challenge before launching pytest.
6. IF the digest check in criterion 5 fails, THEN THE Outcome_Classifier SHALL record `INFRASTRUCTURE_ERROR` for that Execution with the reason "code digest mismatch".
7. IF an Execution exceeds the Execution_Timeout, THEN THE Test_Runner SHALL terminate the subprocess's process group, including child processes that remain in that group, and THE Outcome_Classifier SHALL record `TIMEOUT`.
8. WHEN an Execution ends, THE Test_Runner SHALL delete the Disposable_Copy.
9. IF the Test_Runner cannot create the Disposable_Copy, launch the subprocess, or read the Phase_Results, THEN THE Outcome_Classifier SHALL record `INFRASTRUCTURE_ERROR` with the reason.
10. THE Report SHALL record the pytest argument array, the environment variable allowlist names, and the Execution_Timeout.

### Requirement 9: Phase-Aware Outcome Classification

**User Story:** As a Visitor, I want each execution classified from per-phase pytest results, so that a crash or setup failure is never counted as a detected fault.

#### Acceptance Criteria

1. THE Test_Runner SHALL capture collection, setup, call, and teardown Phase_Results separately for every node ID in every Execution.
2. THE Outcome_Classifier SHALL classify each Execution from Phase_Results and Test_Runner status, using the pytest exit code only as supporting data and never as the sole basis of an Outcome.
3. WHEN the executed node IDs equal the Claim node IDs, every node ID has valid collection, setup, call, and teardown Phase_Results, no node ID has a setup or teardown error, no node ID is skipped, xfailed, or xpassed, no condition at Outcome_Precedence levels 1 through 8 applies, and at least one node ID failed the call phase, THE Outcome_Classifier SHALL record `KILLED` with the failing node IDs.
4. WHEN the executed node IDs equal the Claim node IDs and every node ID was collected, passed setup, passed the call phase, and passed teardown, with no skip, xfail, or xpass, THE Outcome_Classifier SHALL record `SURVIVED`.
5. IF collection of any Claim node ID fails for a Mutant or Controlled_Challenge, THEN THE Outcome_Classifier SHALL record `COLLECTION_ERROR` with the error text.
6. IF any Claim node ID errors in the setup or teardown phase, THEN THE Outcome_Classifier SHALL record `TEST_ERROR` with the node IDs and phases.
7. IF no Claim node ID reaches the call phase, THEN THE Outcome_Classifier SHALL record `NO_EXECUTED_TESTS`.
8. IF the executed node IDs differ from the Claim node IDs, any node ID is skipped, xfailed, or xpassed, or any node ID lacks a call-phase result while other node IDs have one, THEN THE Outcome_Classifier SHALL record `INCOMPLETE_EXECUTION` with the missing, extra, skipped, xfailed, or xpassed node IDs.
9. IF pytest exits with a non-zero code and the Phase_Results show no call-phase failure, THEN THE Outcome_Classifier SHALL record an Outcome other than `KILLED`.
10. WHEN more than one condition applies to one Execution, THE Outcome_Classifier SHALL record the Outcome of the first applicable condition in this Outcome_Precedence order: (1) `INVALID_MUTANT` for a Mutant that fails compilation; (2) `TIMEOUT`, then `INFRASTRUCTURE_ERROR` for process launch, signal, or digest failures; (3) `INFRASTRUCTURE_ERROR` for missing, malformed, or contradictory execution reports; (4) `COLLECTION_ERROR`; (5) `TEST_ERROR` for setup or teardown errors; (6) `EMPTY_CLAIM`; (7) `NO_EXECUTED_TESTS`; (8) `INCOMPLETE_EXECUTION` for missing, extra, skipped, xfailed, or xpassed tests; (9) `KILLED` for a conclusive call-phase failure; (10) `SURVIVED` for a complete passing Execution.
11. FOR ALL sets of Phase_Results, THE Outcome_Classifier SHALL assign exactly one Outcome (totality property).
12. IF the Phase_Results of an Execution are missing, cannot be parsed, contain contradictory records for one node ID, lack the session-completion record, or are inconsistent with the process exit status, THEN THE Outcome_Classifier SHALL record `INFRASTRUCTURE_ERROR` with the reason "invalid execution report".
13. FOR ALL sets of Phase_Results in which a condition at Outcome_Precedence levels 1 through 8 applies, THE Outcome_Classifier SHALL record an Outcome other than `KILLED`, including when a call-phase failure is present (override property).
14. IF one Claim node ID fails the call phase and the same or another node ID errors in teardown, THEN THE Outcome_Classifier SHALL record `TEST_ERROR`.
15. IF one Claim node ID fails the call phase and another Claim node ID is skipped, THEN THE Outcome_Classifier SHALL record `INCOMPLETE_EXECUTION`.
16. THE Outcome_Classifier SHALL record Baseline_Outcomes only from the Baseline_Outcome value set and Mutant and Controlled_Challenge Outcomes only from the Outcome value set.
17. THE Mutation_Engine SHALL retain mutations of loop and branch predicates, including those that can end a loop early or never, THE Outcome_Classifier SHALL classify an Execution that the Test_Runner terminates at the Execution_Timeout as `TIMEOUT`, and THE Verification_Engine SHALL NOT remove, hide, or reclassify an unfavourable Outcome.

### Requirement 10: Requirement Evidence and Adequacy Ratio

**User Story:** As a Visitor, I want measured results per requirement with inconclusive outcomes shown, so that I can see exactly how strong the evidence is.

#### Acceptance Criteria

1. THE Verification_Engine SHALL compute one Adequacy_Ratio per Scenario per Fixture_Requirement using only Conclusive_Outcomes of generated Mutants associated with that Fixture_Requirement.
2. IF the Adequacy_Ratio denominator is zero, THEN THE Report SHALL record the Adequacy_Ratio as `N/A`.
3. THE Report SHALL include, for each Scenario and Fixture_Requirement, the raw count of every Outcome and the reason for each Inconclusive_Outcome.
4. FOR ALL Reports, for each Scenario and Fixture_Requirement, the generated-Mutant Outcome counts, including `NOT_RUN` and `EMPTY_CLAIM`, SHALL sum to the number of Mutants in the Planned_Mutant_Inventory associated with that Fixture_Requirement, and Controlled_Challenge Outcomes SHALL be counted separately (invariant).
5. WHEN a Scenario and Fixture_Requirement pair has at least one Inconclusive_Outcome, THE Report SHALL mark that pair as Incomplete_Analysis.
6. THE Report SHALL record every measured Outcome as classified and SHALL apply no target, expected, or minimum Adequacy_Ratio to any Scenario.
7. THE Report SHALL list every Mutant with Outcome `SURVIVED` in the `weak` Scenario and `KILLED` in the `improved` Scenario, and every Mutant with Outcome `KILLED` in the `weak` Scenario and `SURVIVED` in the `improved` Scenario.
8. THE Report SHALL list Mutants with Outcome `SURVIVED` in the `improved` Scenario.
9. THE Report SHALL label surviving Mutants as "not detected by the claimed tests" and include the Limitations_Statement text that survivors are not classified as equivalent or non-equivalent.
10. THE Report SHALL omit any line-coverage figure.
11. THE Report SHALL record a reason for every generated Mutant and Controlled_Challenge with an Inconclusive_Outcome, including every excluded and every unexecuted Mutant.
12. WHEN a Scenario and Fixture_Requirement pair has a Baseline_Outcome other than `PASS`, THE Report SHALL keep the full Planned_Mutant_Inventory for that pair and record why no Execution was attempted.

### Requirement 11: Canonical JSON Report

**User Story:** As a Visitor, I want a canonical, downloadable JSON report, so that anyone can compare results byte for byte.

#### Acceptance Criteria

1. THE Report_Serializer SHALL serialize every Report to Canonical_JSON.
2. THE Report SHALL contain an Evidence_Payload, a Run_Metadata section, the Evidence_Hash, and the Limitations_Statement.
3. THE Report_Serializer SHALL compute the Evidence_Hash as the SHA-256 digest of the Canonical_JSON encoding of the Evidence_Payload and SHALL store the Evidence_Hash outside the Evidence_Payload.
4. WHEN a valid Canonical_JSON Report document is provided, THE Report_Serializer SHALL parse the document into a Report object.
5. IF a Report document is malformed, omits a required field, contains an unknown field or a duplicate object key, or has an Evidence_Hash that differs from the digest recomputed from its Evidence_Payload, THEN THE Report_Serializer SHALL return an error naming the field and the reason.
6. FOR ALL valid Report objects, serializing, parsing, and serializing again SHALL produce byte-identical Canonical_JSON (round-trip property).
7. WHEN the bundled reviewed Fixture is run twice with identical Comparable_Inputs and neither Report contains a `TIMEOUT`, `INFRASTRUCTURE_ERROR`, or `NOT_RUN` Outcome or an `UNSTABLE_BASELINE` or `NOT_RUN` Baseline_Outcome, THE two Reports SHALL have byte-identical Evidence_Payloads and equal Evidence_Hashes. This reproducibility is tested for the bundled Fixture by the CLI, the CI_Workflow, and Feasibility_Gate_B, and is not claimed for other inputs. A Recorded_Report that contains a `TIMEOUT` Outcome is outside this reproducibility claim. The CI_Workflow SHALL still perform the comparison and report the result.
8. THE Report_Serializer SHALL place Run identifiers, timestamps, execution durations, temporary paths, Evidence_Source, execution environment labels, the Evaluated_Source_Revision, and deployment metadata only in the Run_Metadata section.
9. WHEN the Verification_Engine adds error text from an Execution to the Evidence_Payload, THE Verification_Engine SHALL replace every Disposable_Copy path in that text with a fixed placeholder.
10. THE Run_Metadata SHALL record the Evaluated_Source_Revision, and a committed Recorded_Report SHALL record the revision that was evaluated rather than the commit that contains the Recorded_Report.
11. THE project documentation SHALL publish the Canonical_JSON serialization contract, including number formatting, string escaping, and list ordering.
12. THE project documentation and the Limitations_Statement SHALL state that the Evidence_Hash identifies Evidence_Payload content and does not prove authenticity or correctness.
13. THE project documentation SHALL state that GhostProof does not guarantee identical Outcomes for flaky, unstable, or timing-dependent Executions.

### Requirement 12: Reproducible Local CLI

**User Story:** As a reviewer, I want to reproduce a report locally from the command line, so that I can verify results without the hosted application.

#### Acceptance Criteria

1. WHEN a user runs the CLI with a bundled Fixture_ID, THE CLI SHALL execute a Run with the Verification_Engine and write the Report as Canonical_JSON to a user-specified output file path.
2. IF the CLI receives a Fixture_ID that is not in the Fixture_Registry, THEN THE CLI SHALL exit with a non-zero exit code and print the list of valid Fixture_IDs.
3. WHEN a user runs the CLI comparison command with two Report files, THE CLI SHALL compare the Evidence_Payloads, ignore the Run_Metadata, report one of `identical`, `different`, or `not comparable` (when the Comparable_Inputs differ), and list each differing field path.
4. THE CLI SHALL produce Reports through the same Verification_Engine code path that the Backend uses.
5. THE Verification_Engine SHALL import and run with only Python 3.12, the standard library, and pytest installed, without FastAPI or any Frontend dependency.
6. THE CLI SHALL accept Fixtures only by bundled Fixture_ID and SHALL accept no fixture directory path, source path, test path, or execution parameter other than the output file path.

### Requirement 13: Continuous Integration Reproducibility

**User Story:** As a reviewer, I want CI to rerun the reference experiment, so that committed evidence is checked against fresh execution.

#### Acceptance Criteria

1. WHEN a commit is pushed to the public repository, THE CI_Workflow SHALL run GhostProof's automated tests on Python 3.12.
2. WHEN a commit is pushed to the public repository, THE CI_Workflow SHALL run the CLI on the bundled Fixture and compare the Evidence_Payload of the result with the Evidence_Payload of the committed Recorded_Report using the CLI comparison command.
3. IF the CLI comparison reports `different` or `not comparable`, THEN THE CI_Workflow SHALL fail and output the comparison result and the differing field paths.
4. THE Report produced by the CI_Workflow SHALL record the execution environment label `ci`.
5. THE project documentation SHALL state that checksums and CI provide reproducibility and change-detection evidence and do not provide tamper-proof security.
6. WHEN the fresh Report and the Recorded_Report differ only in Run_Metadata fields, including the Evaluated_Source_Revision, timestamps, and Evidence_Source, THE CI_Workflow SHALL pass the comparison step.
7. WHEN the CI_Workflow completes the reference CLI Run, THE CI_Workflow SHALL publish the produced Report as a workflow artifact.

### Requirement 14: Trust Boundary and Input Restrictions

**User Story:** As the operator, I want the public application to execute only reviewed bundled fixtures with fixed parameters, so that visitors cannot direct what code runs.

#### Acceptance Criteria

1. THE Backend SHALL accept a Run request containing exactly one field, the Fixture_ID.
2. IF a Run request Fixture_ID is not in the server-side Fixture_Registry allowlist, THEN THE Backend SHALL reject the request with HTTP 404 and start no Run.
3. IF a Run request contains any field other than the Fixture_ID, or a Fixture_ID that is not a string matching the documented identifier pattern, THEN THE Backend SHALL reject the request with HTTP 422 and start no Run.
4. THE Backend SHALL derive every file path, pytest argument, node ID, marker selection, timeout, and environment variable used in a Run from the GhostProof release and the bundled Fixture only.
5. THE Backend SHALL expose no endpoint that accepts source code, test code, file uploads, repository URLs, file paths, shell commands, pytest marker expressions, or execution parameters.
6. THE project documentation SHALL define the trusted computing base as the human-reviewed GhostProof release and bundled Fixtures.
7. THE project documentation and Frontend SHALL describe subprocesses and Disposable_Copies as isolation for repeatability and SHALL omit any claim that they provide secure sandboxing.
8. THE project documentation SHALL list malicious tests, compromised hosting platforms, and dishonest repository administrators as outside the MVP threat model.
9. THE project documentation SHALL state that the Backend allowed-origins configuration restricts browser cross-origin access only and is not an authorization or execution-safety control.

### Requirement 15: Run Control and Concurrency

**User Story:** As the operator, I want at most one active run, with extra requests declined clearly, so that the free backend stays within its resources.

#### Acceptance Criteria

1. WHILE no Run is active, WHEN the Backend accepts a valid Run request, THE Run_Controller SHALL start one Run that evaluates both the `weak` and `improved` Scenarios of the requested Fixture and return a Run identifier and status `running` within 2 seconds (provisional).
2. WHILE a Run is active, IF the Backend receives another Run request, THEN THE Run_Controller SHALL reject the request with HTTP 409, a `busy` error code, and the identifier of the active Run, and start no Run.
3. THE Run_Controller SHALL hold no queue of pending Runs.
4. WHEN a client requests the status of a Run, THE Backend SHALL return one of `running`, `completed`, or `failed`, the count of finished Executions, and the count of planned Executions.
5. IF a Run exceeds the Run_Deadline, THEN THE Verification_Engine SHALL stop the Run and produce a Report marked Incomplete_Analysis in which every unexecuted or interrupted planned Mutant and Controlled_Challenge is recorded with Outcome `NOT_RUN` and the reason "run deadline exceeded", and THE Run_Controller SHALL mark the Run `failed` with the reason "run deadline exceeded" and keep that Report.
6. WHEN a Run is marked `failed`, THE Backend SHALL return the failure reason with the Run status.
7. IF a client requests the status or Report of an unknown Run identifier or of a Run whose Report the Run_Controller has discarded, THEN THE Backend SHALL return HTTP 404.
8. THE Backend SHALL store Run state and Reports only in process memory or temporary storage.
9. FOR ALL sets of concurrent valid Run requests received while no Run is active, THE Run_Controller SHALL start exactly one Run and reject every other request in the set with HTTP 409 (atomic admission property).
10. WHEN a sixth live Run reaches status `completed` or `failed`, THE Run_Controller SHALL discard the oldest retained terminal Report so that at most five terminal live Reports are retained.
11. IF retaining a terminal live Report would exceed the provisional report retention budget, THEN THE Run_Controller SHALL discard the oldest retained terminal Reports until the retained total fits within the budget.
12. WHILE a Run is active, THE Run_Controller SHALL retain that Run's state and partial results without eviction.
13. IF a Run identifier in a request path does not match the documented Run identifier pattern, THEN THE Backend SHALL reject the request with HTTP 422.

### Requirement 16: Backend API

**User Story:** As a Frontend developer, I want a small, documented JSON API, so that the Frontend can list fixtures, run verifications, and fetch reports.

#### Acceptance Criteria

1. THE Backend SHALL expose only these operations: `GET /api/v1/health`, `GET /api/v1/fixtures`, `GET /api/v1/fixtures/{fixture_id}`, `POST /api/v1/runs`, `GET /api/v1/runs/{run_id}`, and `GET /api/v1/runs/{run_id}/report`.
2. WHEN a client requests `GET /api/v1/health`, THE Backend SHALL return HTTP 200 with the GhostProof version and the Evaluated_Source_Revision of the deployed release.
3. WHEN a client requests `GET /api/v1/fixtures`, THE Backend SHALL return each Fixture's Fixture_ID, title, description, and Fixture_Requirement identifiers, sorted by Fixture_ID.
4. WHEN a client requests `GET /api/v1/fixtures/{fixture_id}` for a bundled Fixture_ID, THE Backend SHALL return the Fixture_Requirements, Symbol_Associations, Controlled_Challenge description, and the source text of the Production_Code and of each Scenario's test files, byte-exact: decoding the returned representation SHALL yield exactly the bundled file bytes, with original line endings, Unicode text, and the presence or absence of a trailing newline unchanged.
5. WHEN a client requests `GET /api/v1/runs/{run_id}/report` for a Run with status `completed` or a `failed` Run that has a Report, THE Backend SHALL return the Canonical_JSON Report with Evidence_Source `live` as a downloadable `application/json` document.
6. IF any API request fails, THEN THE Backend SHALL return a JSON error body containing a machine-readable error code and a human-readable message.
7. THE Backend SHALL publish its API contract as an OpenAPI document generated from the FastAPI application and committed to the repository, and the deployed Backend SHALL serve no documentation or schema route beyond the operations in criterion 1.
8. THE Backend SHALL accept cross-origin requests only from origins listed in its allowed-origins configuration.
9. IF a client requests `GET /api/v1/fixtures/{fixture_id}` with a Fixture_ID that is not in the Fixture_Registry, THEN THE Backend SHALL return HTTP 404.

### Requirement 17: Frontend Functional Scope

**User Story:** As a Visitor, I want a web interface for selecting a scenario, running verification, and inspecting evidence, so that I can use GhostProof without command-line tools.

#### Acceptance Criteria

1. WHEN a Visitor opens the Frontend, THE Frontend SHALL display the available Fixtures and their Scenarios for selection.
2. WHEN a Visitor starts verification for a selected Fixture, THE Frontend SHALL send a Run request containing only the Fixture_ID.
3. WHILE a Run is `running`, THE Frontend SHALL poll Run status at an interval between 1 and 5 seconds (provisional) and display finished and planned Execution counts.
4. WHEN a Report is available, THE Frontend SHALL display, for each Fixture_Requirement, the Claim node IDs, Baseline_Outcome, Adequacy_Ratio, raw Outcome counts, exclusion reasons, and Incomplete_Analysis marker for each Scenario.
5. WHEN a Visitor selects a Mutant, THE Frontend SHALL display the Mutant_ID, Mutation_Operator_Family, original and mutated source lines as a difference, associated Fixture_Requirements, and the Outcome and Phase_Results for each Scenario.
6. THE Frontend SHALL display a weak-versus-improved comparison for each Fixture_Requirement, including the Mutant lists defined in Requirement 10.7 and 10.8.
7. THE Frontend SHALL display Controlled_Challenge results in a section separate from generated Mutant results, labeled "predeclared controlled challenge".
8. THE Frontend SHALL display the Release_Provenance, the Comparable_Inputs, and the Limitations_Statement for each displayed Report.
9. THE Frontend SHALL provide a control that downloads the displayed Report as Canonical_JSON.
10. THE Frontend SHALL validate the structure of every Report against the Report contract before display.
11. IF a Report fails structural validation, THEN THE Frontend SHALL display a message stating that the Report could not be read and display no partial results from that Report.
12. THE Frontend SHALL make every control operable by keyboard and SHALL convey every Outcome and status by text, not by color alone.
13. THE Frontend SHALL announce loading, status, and error state changes through an accessible live region.
14. WHEN a Frontend control receives keyboard focus, THE Frontend SHALL display a visible focus indicator on that control.
15. THE Frontend SHALL render text with a contrast ratio of at least 4.5:1 for normal text and 3:1 for large text against its background.
16. THE project documentation SHALL state WCAG 2.2 Level AA as the Frontend accessibility target and SHALL omit any claim of certified WCAG compliance.

### Requirement 18: Frontend Availability States and Recorded Evidence

**User Story:** As a Visitor, I want the site to stay useful when the backend is asleep or down, and to know whether I am seeing live or recorded evidence.

#### Acceptance Criteria

1. THE Frontend SHALL bundle at least one Recorded_Report produced by the reference CLI Run and display Recorded_Reports without any Backend request.
2. WHILE the Frontend displays a Recorded_Report, THE Frontend SHALL show a persistent label "Recorded evidence" with the Report's recording timestamp, execution environment label, and Evaluated_Source_Revision.
3. WHILE the Frontend displays a Report with Evidence_Source `live`, THE Frontend SHALL show a persistent label "Live run" with the Run identifier and start timestamp.
4. THE Frontend SHALL display a Recorded_Report only with Evidence_Source `recorded` and SHALL present no Recorded_Report as a newly executed Run.
5. WHEN the Frontend loads, THE Frontend SHALL request Backend health and display a loading state until the first response or timeout.
6. WHILE Backend health has not responded and fewer than 90 seconds (provisional) have elapsed, THE Frontend SHALL display a backend-starting state and keep Recorded_Reports available.
7. IF Backend health does not respond within 90 seconds (provisional), THEN THE Frontend SHALL display a backend-unavailable state, a retry control, and keep Recorded_Reports available.
8. IF the Backend rejects a Run request as `busy`, THEN THE Frontend SHALL display a busy state stating that another verification is running and offer a retry control.
9. IF a Run is marked `failed` with the reason "run deadline exceeded", THEN THE Frontend SHALL display a timeout state with the reason.
10. WHEN the Frontend displays a Report containing any Incomplete_Analysis, THE Frontend SHALL display an incomplete-result state identifying each affected Scenario and Fixture_Requirement.
11. IF the Backend returns an HTTP 4xx or 5xx response, THEN THE Frontend SHALL display the HTTP status and the error message from the response body.
12. THE Frontend SHALL import a Report and a Fixture_Snapshot as raw text using strict UTF-8 decoding, and SHALL keep the exact source text and line endings of every Fixture_Snapshot file unchanged for verification.
13. THE Frontend SHALL accept a Fixture_Snapshot as verified fixture context for a Report only if all of the following hold: the Fixture_ID and the Evaluated_Source_Revision equal those of the Report; the Manifest_Digest, every File_Digest, and the Production_Code_Digest recomputed from the snapshot text equal the values in the Report's Comparable_Inputs; every path is a relative path inside the Fixture_Root with no `..` segment, absolute path, backslash, or duplicate; the snapshot JSON has no duplicate object key and no unknown or missing field; and the set of files equals the manifest's Allowed_Files with none unexpected or missing.
14. IF Fixture_Snapshot validation fails, THEN THE Frontend SHALL withhold all fixture context, show the failed check, and SHALL still display an otherwise valid Report.
15. THE Frontend and the project documentation SHALL NOT describe a verified Fixture_Snapshot as proof of authenticity.

### Requirement 19: Deployment Feasibility Gates

**User Story:** As the operator, I want hosted pytest execution proven in two gates, first as a smoke test and then as a full acceptance test, so that the project does not depend on an unverified free platform.

#### Acceptance Criteria

1. Feasibility_Gate_A SHALL be the first implementation milestone and SHALL complete before Frontend or Backend feature work beyond the probe itself.
2. WHEN Feasibility_Gate_A is executed against the hosted deployment, Feasibility_Gate_A SHALL record pass or fail with measured values for: public Frontend accessibility, FastAPI Backend deployment, Python 3.12 availability, a passing pytest subprocess, a failing pytest subprocess, Execution_Timeout enforcement, temporary-directory creation and cleanup, peak memory and elapsed time of the probe, cross-origin configuration, and zero-cost hosting eligibility.
3. Feasibility_Gate_A SHALL require neither the complete Verification_Engine, nor the full reference Run, nor waiting through the full hosting hibernation period.
4. WHEN the Verification_Engine and Backend API are functional, Feasibility_Gate_B SHALL be executed against the hosted deployment before the public release.
5. WHEN Feasibility_Gate_B is executed, Feasibility_Gate_B SHALL record measured values for: complete reference Run duration, aggregate peak memory of the Backend process and its pytest subprocesses, Report size, rejection of a concurrent Run request with HTTP 409, Frontend and Backend release compatibility, and agreement of the hosted Evidence_Payload with the CLI Evidence_Payload under the CLI comparison command. Aggregate peak memory evidence MAY be a host dashboard reading, or a lifetime memory peak (Linux cgroup v2 `memory.peak`) of a cgroup verified to contain both the Backend process and its pytest subprocesses, read without resetting any kernel counter. Such a lifetime peak SHALL be recorded and labelled as a conservative upper bound for the cgroup lifetime, not as per-request memory, and SHALL count as evidence only if it is below the provisional 450 MB (450,000,000 bytes) limit and the cgroup records no OOM kill. This evidence rule applies to both the Feasibility_Gate_B aggregate peak memory in this criterion and the Feasibility_Gate_A probe peak memory item listed in 19.2 (Gate A row A8); no other item in 19.2 is affected. A measurement that is missing, inaccessible, malformed, or from an unverified cgroup SHALL be recorded as not measured and SHALL NOT count as a pass.
6. WHEN Feasibility_Gate_B is executed, Feasibility_Gate_B SHALL record the measured Backend cold-start time and recovery behavior after hibernation, or the reason the measurement could not be taken.
7. Feasibility_Gate_B SHALL compare the measured aggregate peak memory with the provisional limit of 450 MB and the measured reference Run duration with the 60-second design target, and SHALL record the comparisons as measurements of one deployment, not as benchmark results.
8. IF any item of Feasibility_Gate_A or Feasibility_Gate_B fails, THEN the project SHALL stop the implementation work affected by that item and request a human deployment decision before proceeding.
9. WHEN Feasibility_Gate_B passes, THE project SHALL record the validated values of Execution_Timeout, Run_Deadline, health wait time, memory limit, and report retention budget in the repository before they are used as configuration defaults.
10. WHILE the Backend is sleeping or unavailable, THE Frontend SHALL remain reachable at its public URL.

### Requirement 20: Provisional Hosting and Build

**User Story:** As the operator, I want the Frontend and Backend deployable at zero cost on replaceable hosts, so that the public application can run while hosting is provisional.

#### Acceptance Criteria

1. THE Frontend SHALL build with Vite into static files that Cloudflare Pages can serve without a server-side runtime.
2. THE Frontend SHALL read the Backend base URL from build-time configuration.
3. THE Backend SHALL run as a single web service process on Python 3.12 that binds to the port given by the `PORT` environment variable.
4. THE Backend deployment artifact SHALL include all bundled Fixtures.
5. THE repository SHALL keep Cloudflare Pages and Render deployment configuration in files separate from application code.
6. THE deployment SHALL use only zero-cost service tiers, with no database, authentication service, or paid runtime AI.

### Requirement 21: Expected Controlled Demonstration (Acceptance Targets)

**User Story:** As a hackathon judge, I want the bundled fixture to demonstrate a measurable difference between the suites, so that the demo shows the method working.

These criteria are acceptance targets for the Fixture design. They are not existing measured results. If a reference Run misses a target, the Fixture is revised through human review; GhostProof's measured Report is never altered to meet a target.

#### Acceptance Criteria

1. WHEN the reference Run executes the bundled Fixture, THE Report SHALL show Baseline_Outcome `PASS` for every non-empty Claim in both Scenarios.
2. WHEN the reference Run executes the bundled Fixture, THE Report SHALL show at least one generated Mutant with Outcome `SURVIVED` in the `weak` Scenario and `KILLED` in the `improved` Scenario.
3. WHEN the reference Run executes the bundled Fixture, THE Report SHALL show the Controlled_Challenge with Outcome `SURVIVED` in the `weak` Scenario and `KILLED` in the `improved` Scenario.

## Non-Goals

- Executing arbitrary repositories, uploaded code, or user-supplied tests.
- General Git and dependency governance.
- Languages other than Python and test runners other than pytest.
- Automatic code repair.
- Runtime LLM judgment or any paid runtime AI.
- Coverage instrumentation or line-coverage inference.
- Resistance to malicious tests.
- Windows execution support, and guaranteed termination of processes that leave their process group, in the MVP.
- Tamper-proof security claims.
- Extending Kiro Crew or building a separate Crew application.
- Paid infrastructure, authentication, or database systems.
- Changes to unrelated projects, or importing or modifying existing Codex configurations or personal skills.
- General benchmark claims based on a single synthetic experiment.
- A general-purpose fixture editing or authoring system.
- Identity (`is`, `is not`) and membership (`in`, `not in`) comparison mutation, unless added through human approval.
- Final visual design. "Forensic Laboratory" is a provisional design direction; theme, colors, typography, animation, and detailed layout are decided in a separate human-approved UI design phase after the core engine and API work.

## Hackathon and Project Constraints

- Category: Frankenstein.
- Internal deadline: December 4, 2026, 10:00 PM IST. Official deadline: December 5, 2026, 3:30 AM IST.
- Public GitHub repository under the MIT license (proposed).
- Root `.kiro` directory committed, including specs and project-specific steering.
- Working public application URL.
- Reproducible evidence: committed Recorded_Report plus CLI and CI_Workflow reproduction.
- Public demonstration video under three minutes.
- Zero additional spending.
- Approved stack: Python 3.12, standard-library `ast`, pytest, FastAPI, React, TypeScript, Vite, JSON API and report contracts, Cloudflare Pages and Render Free (both provisional and conditional on Requirement 19 and zero additional spending), GitHub Actions.
- Kiro usage: Kiro CLI for specifications, backend development, and testing; Kiro IDE for specification review and frontend development; Kiro Crew optionally for independent QA; one meaningful, bounded verification hook; lightweight property-based testing where appropriate (manifest round-trip, report round-trip, mutation determinism, outcome classification totality and override, atomic run admission, outcome-count invariant).

## Items Requiring Human Approval

1. **Provisional numeric limits** pending Feasibility_Gate_A and Feasibility_Gate_B measurements: Execution_Timeout (30 s), Run_Deadline (10 min upper bound, to be replaced by a measured maximum), memory ceiling (450 MB), Run-start response time (2 s), health wait before "unavailable" (90 s), status poll interval (1–5 s), and the report retention size budget (no value proposed yet).
2. **Outcome for baseline-excluded Mutants**: this draft records Mutants of a pair with Baseline_Outcome `BASELINE_FAILED` or `UNSTABLE_BASELINE` as `NOT_RUN` with the baseline outcome as the reason (Requirement 7.4), and Mutants of an empty Claim as `EMPTY_CLAIM` (Requirement 4.5). Confirm, or choose dedicated Outcome codes.

## Deferred to design.md

These choices do not change product behavior stated above and are decided in design.md:

- Exact Fixture_ID and Run identifier patterns and the Mutant_ID string format.
- Fixture_Manifest JSON schema and field names.
- Canonical_JSON contract details: number formatting, string escaping, and list ordering per field.
- Production_Code_Digest construction order.
- AST traversal order, the supported Conditional_Predicate node types, handling of chained comparisons, and handling of nested symbols.
- Phase_Result capture mechanism and normalization rules for error text.
- The pytest argument array, trusted pytest configuration, and environment-variable allowlist contents.
- Subprocess and child-process termination mechanism.
- API request and response schemas and the error-code catalog.
- Report schema versioning and Frontend–Backend compatibility check.
- Frontend component structure (visual design remains in the separate UI design phase).
