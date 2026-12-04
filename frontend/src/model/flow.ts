// Evidence Flow: same mutant, two suites. Pairs the weak and improved outcomes of ONE report only.

import { OUTCOMES } from "../report/types.ts";
import type { Outcome } from "../report/types.ts";
import type { Strand } from "./workbench.ts";

export interface Transition { from: Outcome; to: Outcome; strands: Strand[] }

export interface FlowModel {
  left: { outcome: Outcome; strands: Strand[] }[];    // weak outcome nodes with at least one strand
  right: { outcome: Outcome; strands: Strand[] }[];   // improved outcome nodes with at least one strand
  transitions: Transition[];                           // only transitions that occur
  matrix: { from: Outcome; to: Outcome; count: number; strands: Strand[] }[]; // all 11 x 11 cells, zeros kept for the table
  total: number;
}

export function buildFlow(strands: Strand[]): FlowModel {
  const cells = new Map<string, Strand[]>();
  for (const s of strands) {
    const k = `${s.weak.outcome}>${s.improved.outcome}`;
    (cells.get(k) ?? cells.set(k, []).get(k)!).push(s);
  }
  const matrix = OUTCOMES.flatMap((from) => OUTCOMES.map((to) => {
    const list = cells.get(`${from}>${to}`) ?? [];
    return { from, to, count: list.length, strands: list };
  }));
  const node = (side: "weak" | "improved") =>
    OUTCOMES.map((o) => ({ outcome: o, strands: strands.filter((s) => s[side].outcome === o) })).filter((n) => n.strands.length > 0);
  return {
    left: node("weak"), right: node("improved"),
    transitions: matrix.filter((c) => c.count > 0).map((c) => ({ from: c.from, to: c.to, strands: c.strands })),
    matrix, total: strands.length,
  };
}
