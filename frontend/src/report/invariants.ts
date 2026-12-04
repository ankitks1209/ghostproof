// Accounting invariants (Requirements 10.4 to 10.12). Mirrors ghostproof/engine/report.py `_invariants`.

import { compareCodePoints, encodeCanonical } from "./canonical.ts";
import { OUTCOMES, ReportError } from "./types.ts";
import type { Report } from "./types.ts";

const CONCLUSIVE = new Set(["KILLED", "SURVIVED"]);

function inv(path: string, ok: boolean, reason: string): void {
  if (!ok) throw new ReportError(path, reason, "invariant_violation");
}

// Order-insensitive deep equality (object keys are compared as Canonical_JSON).
function sameJson(a: unknown, b: unknown): boolean {
  return encodeCanonical(a) === encodeCanonical(b);
}

function sorted(xs: string[]): string[] {
  return [...xs].sort(compareCodePoints);
}

function sortedUnique(xs: string[]): boolean {
  return xs.every((x, i) => i === 0 || compareCodePoints(xs[i - 1], x) < 0);
}

export function checkInvariants(report: Report): void {
  const payload = report.evidence_payload;
  const base = "/evidence_payload";
  const inv_ = payload.mutation.inventory;

  const keyOf = (m: (typeof inv_)[number]): (string | number)[] => [
    m.file, m.location.start_line, m.location.start_col_byte, m.location.end_line, m.location.end_col_byte,
    m.location.operator_index, m.family, m.replacement_norm,
  ];
  const cmp = (a: (string | number)[], b: (string | number)[]): number => {
    for (let i = 0; i < a.length; i++) {
      if (a[i] === b[i]) continue;
      if (typeof a[i] === "string" && typeof b[i] === "string") return compareCodePoints(a[i] as string, b[i] as string);
      return a[i] < b[i] ? -1 : 1;
    }
    return 0;
  };
  for (let i = 1; i < inv_.length; i++) {
    inv(`${base}/mutation/inventory`, cmp(keyOf(inv_[i - 1]), keyOf(inv_[i])) <= 0, "inventory is not in the documented order");
  }
  const ids = inv_.map((m) => m.mutant_id);
  inv(`${base}/mutation/inventory`, new Set(ids).size === ids.length, "duplicate mutant_id");
  inv_.forEach((m, i) =>
    inv(`${base}/mutation/inventory/${i}/requirement_ids`, sortedUnique(m.requirement_ids), "requirement_ids must be sorted and unique"));

  const tally: Record<string, number> = { no_op: 0, structure_mismatch: 0, unlocatable_operator: 0 };
  payload.mutation.discards.records.forEach((rec, i) => {
    const reason = String(rec["reason"]);
    inv(`${base}/mutation/discards/records/${i}/reason`, reason in tally, "unknown discard reason");
    tally[reason] += 1;
  });
  inv(`${base}/mutation/discards/counts`, sameJson(payload.mutation.discards.counts, tally), "counts do not equal the discard records");

  const challenges = payload.controlled_challenges;
  inv(`${base}/controlled_challenges`, new Set(challenges.map((c) => c.challenge_id)).size === challenges.length, "duplicate challenge_id");

  const scen = payload.scenarios;
  const reqs = sorted(Object.keys(scen.weak.requirements));
  inv(`${base}/scenarios`, sameJson(reqs, sorted(Object.keys(scen.improved.requirements))), "weak and improved must cover the same requirements");
  const byReq: Record<string, string[]> = Object.fromEntries(reqs.map((r) => [r, [] as string[]]));
  for (const m of inv_) {
    for (const r of m.requirement_ids) {
      inv(`${base}/mutation/inventory`, r in byReq, `mutant references undeclared requirement ${r}`);
      byReq[r].push(m.mutant_id);
    }
  }

  for (const sname of ["weak", "improved"] as const) {
    for (const r of reqs) {
      const p = `${base}/scenarios/${sname}/requirements/${r}`;
      const ev = scen[sname].requirements[r];
      inv(`${p}/claim`, sortedUnique(ev.claim), "claim must be sorted and unique");
      const mr = ev.mutant_results;
      const cr = ev.challenge_results;
      inv(`${p}/mutant_results`, sameJson(sorted(Object.keys(mr)), sorted(byReq[r])), "keys must equal the planned mutants associated with the requirement");
      const wantCh = sorted(challenges.filter((c) => c.requirement_id === r).map((c) => c.challenge_id));
      inv(`${p}/challenge_results`, sameJson(sorted(Object.keys(cr)), wantCh), "keys must equal the challenges targeting the requirement");
      const all = [...Object.entries(mr).map(([k, v]) => ["mutant_results", k, v] as const),
                   ...Object.entries(cr).map(([k, v]) => ["challenge_results", k, v] as const)];
      for (const [kind, k, res] of all) {
        if (!CONCLUSIVE.has(res.outcome)) inv(`${p}/${kind}/${k}/reason`, res.reason !== null, "inconclusive result needs a reason");
      }
      const b = ev.baseline.outcome;
      inv(`${p}/baseline`, (b === "EMPTY_CLAIM") === (ev.claim.length === 0), "EMPTY_CLAIM baseline must match an empty claim");
      if (b === "EMPTY_CLAIM") inv(p, all.every(([, , x]) => x.outcome === "EMPTY_CLAIM"), "empty claim implies every result is EMPTY_CLAIM");
      if (b === "BASELINE_FAILED" || b === "UNSTABLE_BASELINE") {
        inv(p, all.every(([, , x]) => x.outcome === "NOT_RUN"), "a failed or unstable baseline implies every result is NOT_RUN");
      }
      const counts: Record<string, number> = Object.fromEntries(OUTCOMES.map((o) => [o, 0]));
      for (const res of Object.values(mr)) counts[res.outcome] += 1;
      const s = ev.summary;
      const total = OUTCOMES.reduce((n, o) => n + counts[o], 0);
      inv(`${p}/summary/counts`, sameJson(Object.fromEntries(OUTCOMES.map((o) => [o, s.counts[o]])), counts) && Object.keys(s.counts).length === OUTCOMES.length,
        "counts do not equal the tally of mutant_results");
      inv(`${p}/summary/planned_mutants`, s.planned_mutants === byReq[r].length && byReq[r].length === total,
        "planned_mutants must equal the associated mutants and the sum of counts");
      const conclusive = counts.KILLED + counts.SURVIVED;
      const want = conclusive ? { killed: counts.KILLED, conclusive } : "N/A";
      inv(`${p}/summary/adequacy`, sameJson(s.adequacy, want), "adequacy does not match the counts");
      const incomplete = all.some(([, , x]) => !CONCLUSIVE.has(x.outcome));
      inv(`${p}/summary/incomplete_analysis`, s.incomplete_analysis === incomplete, "incomplete_analysis must be true exactly when a result is inconclusive");
    }
  }
  for (const c of challenges) inv(`${base}/controlled_challenges`, reqs.includes(c.requirement_id), "challenge targets an unknown requirement");

  const want: Record<string, unknown> = {};
  for (const r of reqs) {
    const w = scen.weak.requirements[r].mutant_results;
    const i = scen.improved.requirements[r].mutant_results;
    const list = byReq[r];
    want[r] = {
      weak_survived_improved_killed: list.filter((m) => w[m].outcome === "SURVIVED" && i[m].outcome === "KILLED"),
      weak_killed_improved_survived: list.filter((m) => w[m].outcome === "KILLED" && i[m].outcome === "SURVIVED"),
      improved_survived: list.filter((m) => i[m].outcome === "SURVIVED"),
    };
  }
  inv(`${base}/comparisons`, sameJson(Object.fromEntries(Object.keys(payload.comparisons).sort(compareCodePoints).map((k) => [k, payload.comparisons[k]])),
    Object.fromEntries(Object.keys(want).sort(compareCodePoints).map((k) => [k, want[k]]))), "comparisons do not match the results");
}
