// The Workbench view model: built only from one validated Report. Nothing here is invented or estimated:
// every number is a count of results that are in the Report.

import { OUTCOMES } from "../report/types.ts";
import type { Challenge, ExecutionResult, Mutant, Outcome, Report } from "../report/types.ts";
import { OUTCOME_CLASS } from "./outcomes.ts";

export interface Strand {
  /** `${requirement}::${mutant_id}` or `${requirement}::CC::${challenge_id}`. One logical strand per associated requirement. */
  key: string;
  kind: "mutant" | "challenge";
  requirement: string;
  id: string;
  symbol: string;
  mutant?: Mutant;
  challenge?: Challenge;
  weak: ExecutionResult;
  improved: ExecutionResult;
}

export interface Group { symbol: string; strands: Strand[] }

export interface RequirementCounts {
  requirement: string;
  planned: number;
  perSuite: Record<"weak" | "improved", { counts: Record<Outcome, number>; adequacy: "N/A" | { killed: number; conclusive: number }; incomplete: boolean; baseline: string }>;
}

export interface Workbench {
  requirements: string[];
  strands: Strand[];            // generated mutants only, requirement order then inventory order
  challenges: Strand[];         // predeclared controlled challenge(s), never mixed into the totals
  groups: (requirement: string | "all") => Group[];
  counts: RequirementCounts[];
  uniqueMutants: number;
  discardCounts: Record<string, number>;
  discardRecords: Record<string, unknown>[];
}

export const strandKey = (requirement: string, id: string, kind: "mutant" | "challenge" = "mutant"): string =>
  kind === "mutant" ? `${requirement}::${id}` : `${requirement}::CC::${id}`;

export function buildWorkbench(report: Report): Workbench {
  const p = report.evidence_payload;
  const requirements = Object.keys(p.scenarios.weak.requirements).sort();
  const strands: Strand[] = [];
  for (const r of requirements) {
    for (const m of p.mutation.inventory) {
      if (!m.requirement_ids.includes(r)) continue;
      strands.push({
        key: strandKey(r, m.mutant_id), kind: "mutant", requirement: r, id: m.mutant_id, symbol: m.qualified_symbol, mutant: m,
        weak: p.scenarios.weak.requirements[r].mutant_results[m.mutant_id],
        improved: p.scenarios.improved.requirements[r].mutant_results[m.mutant_id],
      });
    }
  }
  const challenges: Strand[] = p.controlled_challenges.map((c) => ({
    key: strandKey(c.requirement_id, c.challenge_id, "challenge"), kind: "challenge", requirement: c.requirement_id, id: c.challenge_id,
    symbol: p.labels["controlled_challenge"], challenge: c,
    weak: p.scenarios.weak.requirements[c.requirement_id].challenge_results[c.challenge_id],
    improved: p.scenarios.improved.requirements[c.requirement_id].challenge_results[c.challenge_id],
  }));
  const groups = (requirement: string | "all"): Group[] => {
    const out: Group[] = [];
    for (const s of strands) {
      if (requirement !== "all" && s.requirement !== requirement) continue;
      let g = out.find((x) => x.symbol === s.symbol);
      if (!g) out.push((g = { symbol: s.symbol, strands: [] }));
      g.strands.push(s);
    }
    return out;
  };
  const counts: RequirementCounts[] = requirements.map((r) => {
    const side = (s: "weak" | "improved") => {
      const ev = p.scenarios[s].requirements[r];
      return { counts: ev.summary.counts, adequacy: ev.summary.adequacy, incomplete: ev.summary.incomplete_analysis, baseline: ev.baseline.outcome };
    };
    return { requirement: r, planned: p.scenarios.weak.requirements[r].summary.planned_mutants, perSuite: { weak: side("weak"), improved: side("improved") } };
  });
  return {
    requirements, strands, challenges, groups, counts, uniqueMutants: p.mutation.inventory.length,
    discardCounts: p.mutation.discards.counts, discardRecords: p.mutation.discards.records,
  };
}

export function strandsFor(wb: Workbench, requirement: string | "all"): Strand[] {
  return requirement === "all" ? wb.strands : wb.strands.filter((s) => s.requirement === requirement);
}

export const resultFor = (s: Strand, suite: "weak" | "improved"): ExecutionResult => s[suite];

export function isInconclusive(o: Outcome): boolean {
  return OUTCOME_CLASS[o] === "inconclusive" || OUTCOME_CLASS[o] === "not-executed";
}

/** Exact, human-readable description of one result for accessible names and tables. */
export function describeResult(r: ExecutionResult): string {
  return r.reason ? `${r.outcome} (${r.reason})` : r.outcome;
}

export { OUTCOMES };
