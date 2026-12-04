// Report types. The structural contract is contracts/report.schema.json (generated from the Python engine);
// these types describe the shape after validation and are used by the tables.

export const OUTCOMES = [
  "KILLED", "SURVIVED", "INVALID_MUTANT", "TIMEOUT", "INFRASTRUCTURE_ERROR", "COLLECTION_ERROR",
  "TEST_ERROR", "EMPTY_CLAIM", "NO_EXECUTED_TESTS", "INCOMPLETE_EXECUTION", "NOT_RUN",
] as const;
export type Outcome = (typeof OUTCOMES)[number];
export type BaselineOutcome = "PASS" | "EMPTY_CLAIM" | "BASELINE_FAILED" | "UNSTABLE_BASELINE" | "NOT_RUN";

export interface PhaseResult {
  node_id: string; collection: string; setup: string; call: string; teardown: string; error_code: string | null;
}
export interface ExecutionResult {
  outcome: Outcome; error_code: string | null; reason: string | null; detail: Record<string, unknown>; phase_results: PhaseResult[];
}
export interface Diff { first_line: number; original_lines: string[]; mutated_lines: string[] }
export interface Mutant {
  mutant_id: string; file: string; qualified_symbol: string;
  location: { start_line: number; start_col_byte: number; end_line: number; end_col_byte: number; operator_index: number };
  family: string; original_norm: string; replacement_norm: string; requirement_ids: string[];
  mutant_source_sha256: string; diff: Diff;
}
export interface Challenge {
  challenge_id: string; requirement_id: string; description: string; source_sha256: string | null; diff: Diff | null;
}
export interface Summary {
  planned_mutants: number; counts: Record<Outcome, number>;
  adequacy: { killed: number; conclusive: number } | "N/A"; incomplete_analysis: boolean;
}
export interface RequirementEvidence {
  claim: string[];
  baseline: { outcome: BaselineOutcome; error_code: string | null; reason: string | null; detail: Record<string, unknown>;
              samples: { status: string; phase_results: PhaseResult[] }[] };
  mutant_results: Record<string, ExecutionResult>;
  challenge_results: Record<string, ExecutionResult>;
  summary: Summary;
}
export interface Report {
  evidence_hash: string;
  limitations_statement: string;
  evidence_payload: {
    schema_version: string;
    comparable_inputs: Record<string, unknown> & { engine_version: string; schema_version: string; fixture_id: string;
      manifest_digest: string; file_digests: Record<string, string>; pytest_argv_template: string[];
      execution_config: Record<string, unknown>; runtime_versions: Record<string, string> };
    production_code_digest: string;
    scenario_test_digests: Record<string, Record<string, string>>;
    labels: Record<string, string>;
    mutation: { inventory: Mutant[]; discards: { counts: Record<string, number>; records: Record<string, unknown>[] } };
    controlled_challenges: Challenge[];
    scenarios: Record<"weak" | "improved", { requirements: Record<string, RequirementEvidence> }>;
    comparisons: Record<string, { weak_survived_improved_killed: string[]; weak_killed_improved_survived: string[]; improved_survived: string[] }>;
  };
  run_metadata: {
    run_id: string; evidence_source: "live" | "recorded"; run_status: "completed" | "failed"; failure: string | null;
    started_at: string; finished_at: string; durations: Record<string, unknown>;
    provenance: { evaluated_source_revision: string; python_version: string; os: string; environment_label: string; deployment: Record<string, unknown> };
    diagnostics: Record<string, unknown>; cleanup_failures: Record<string, unknown>[];
  };
}

export class ReportError extends Error {
  path: string;
  reason: string;
  code: string;
  constructor(path: string, reason: string, code = "invalid_report") {
    super(`${path || "<root>"}: ${reason}`);
    this.path = path;
    this.reason = reason;
    this.code = code;
  }
}
