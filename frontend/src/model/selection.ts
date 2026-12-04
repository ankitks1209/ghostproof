// Shared selection: requirement, mutant or challenge, suite, Lens and Original/Mutated state. One reducer, so the
// DNA strip, source viewer, inspector, Flow and tables always agree. A new report resets everything.

import type { Strand } from "./workbench.ts";
import { OUTCOME_CLASS } from "./outcomes.ts";

export type SuiteMode = "weak" | "both" | "improved";

export interface Selection {
  requirement: string | "all";
  strandKey: string | null;
  suite: SuiteMode;
  lens: boolean;
  view: "original" | "mutated";
  file: string | null;
}

export type SelectionAction =
  | { type: "requirement"; requirement: string | "all" }
  | { type: "select"; key: string | null; file?: string | null }
  | { type: "suite"; suite: SuiteMode }
  | { type: "lens"; on?: boolean }
  | { type: "view"; view: "original" | "mutated" }
  | { type: "file"; file: string | null };

export function isGhost(s: Strand, suite: SuiteMode): boolean {
  const w = OUTCOME_CLASS[s.weak.outcome] === "survivor";
  const i = OUTCOME_CLASS[s.improved.outcome] === "survivor";
  return suite === "weak" ? w : suite === "improved" ? i : w || i;
}

/** Initial selection for a freshly loaded report: a mutant that survives weak and is killed by improved, else any
 * survivor, else the first strand. It only chooses among results that exist in the report. */
export function initialSelection(strands: Strand[]): Selection {
  const pick =
    strands.find((s) => s.weak.outcome === "SURVIVED" && s.improved.outcome === "KILLED") ??
    strands.find((s) => isGhost(s, "both")) ?? strands[0] ?? null;
  return { requirement: "all", strandKey: pick ? pick.key : null, suite: "both", lens: true, view: "original", file: pick?.mutant?.file ?? null };
}

export function reduceSelection(state: Selection, a: SelectionAction): Selection {
  switch (a.type) {
    case "requirement": return { ...state, requirement: a.requirement };
    case "select": return { ...state, strandKey: a.key, file: a.file !== undefined ? a.file : state.file };
    case "suite": return { ...state, suite: a.suite };
    case "lens": return { ...state, lens: a.on ?? !state.lens };
    case "view": return { ...state, view: a.view };
    case "file": return { ...state, file: a.file };
  }
}

export function stepKey(strands: Strand[], current: string | null, dir: 1 | -1): string | null {
  if (!strands.length) return null;
  const i = strands.findIndex((s) => s.key === current);
  if (i === -1) return strands[dir === 1 ? 0 : strands.length - 1].key;
  return strands[(i + dir + strands.length) % strands.length].key;
}

/** The next ghost (survivor in the selected suite, or either suite in Both mode), wrapping around. */
export function nextGhostKey(strands: Strand[], current: string | null, suite: SuiteMode): string | null {
  const i = strands.findIndex((s) => s.key === current);
  for (let step = 1; step <= strands.length; step++) {
    const s = strands[(Math.max(i, -1) + step + strands.length) % strands.length];
    if (s && isGhost(s, suite) && s.key !== current) return s.key;
  }
  return null;
}
