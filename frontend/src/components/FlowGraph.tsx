// Evidence Flow: same mutant, two suites. Hand-written SVG. One logical strand per mutant and associated requirement,
// left half styled by the weak outcome, right half by the improved outcome. It shows no chronology, coverage or causation.
// The transition matrix table below it carries the same data.

import { OUTCOME_CLASS } from "../model/outcomes.ts";
import { buildFlow } from "../model/flow.ts";
import type { Strand } from "../model/workbench.ts";
import type { Selection, SelectionAction } from "../model/selection.ts";
import { OUTCOMES } from "../report/types.ts";

const ROW = 26;

export function FlowGraph({ strands, sel, dispatch, vertical, title }: { strands: Strand[]; sel: Selection; dispatch: (a: SelectionAction) => void; vertical: boolean; title: string }) {
  const f = buildFlow(strands);
  if (!strands.length) return <p className="muted">No strands to draw.</p>;
  const slotsLeft = new Map<string, number>();
  const slotsRight = new Map<string, number>();
  const pos = (nodes: typeof f.left) => {
    const m = new Map<string, number>();
    let y = 10;
    for (const n of nodes) { m.set(n.outcome, y); y += Math.max(ROW, n.strands.length * 12 + 8) + 8; }
    return { m, end: y };
  };
  const L = pos(f.left), R = pos(f.right);
  const span = Math.max(L.end, R.end, 60);
  const W = 520;
  const xl = 150, xr = W - 150, xm = W / 2;
  // vertical layout swaps axes: weak on top, improved below
  const P = (x: number, y: number) => (vertical ? `${y} ${x}` : `${x} ${y}`);
  const width = vertical ? span : W;
  const height = vertical ? W : span;
  const nodeBox = (side: "L" | "R", outcome: string, y: number, h: number, count: number) => {
    const x = side === "L" ? 8 : W - 142;
    const [bx, by, bw, bh] = vertical ? [y, side === "L" ? 8 : W - 52, Math.max(h, 70), 44] : [x, y, 134, h];
    return (
      <g key={`${side}-${outcome}`} className="node">
        <rect x={bx} y={by} width={bw} height={bh} />
        <text x={bx + 6} y={by + 14}>{outcome}</text>
        <text x={bx + 6} y={by + 28}>{count} {count === 1 ? "strand" : "strands"}</text>
      </g>
    );
  };
  const paths = strands.map((s) => {
    const li = f.left.find((n) => n.outcome === s.weak.outcome)!;
    const ri = f.right.find((n) => n.outcome === s.improved.outcome)!;
    const a = slotsLeft.get(li.outcome) ?? 0; slotsLeft.set(li.outcome, a + 1);
    const b = slotsRight.get(ri.outcome) ?? 0; slotsRight.set(ri.outcome, b + 1);
    const y1 = L.m.get(li.outcome)! + 36 + a * 12 - (li.strands.length > 1 ? 0 : 6);
    const y2 = R.m.get(ri.outcome)! + 36 + b * 12 - (ri.strands.length > 1 ? 0 : 6);
    const ym = (y1 + y2) / 2;
    const left = `M ${P(xl, y1)} C ${P(xl + 60, y1)} ${P(xm - 40, ym)} ${P(xm, ym)}`;
    const right = `M ${P(xm, ym)} C ${P(xm + 40, ym)} ${P(xr - 60, y2)} ${P(xr, y2)}`;
    return { s, left, right };
  });
  const selected = sel.strandKey;
  const label = (s: Strand) => `${s.requirement} ${s.kind === "challenge" ? s.id : s.id.slice(0, 15)}: weak ${s.weak.outcome}, improved ${s.improved.outcome}`;
  return (
    <figure className="flow" style={{ margin: 0 }}>
      <figcaption className="muted">{title}. Each line is one mutant for one requirement. Left half: weak outcome. Right half: improved outcome. Line style carries the outcome class: solid detected, dashed survivor, wavy-dotted inconclusive, sparse dots not executed.</figcaption>
      <svg viewBox={`0 0 ${width} ${height}`} style={vertical ? { width: Math.min(width * 1.4, 360), maxWidth: "100%" } : undefined} role="group" aria-label={`${title}: ${strands.length} strands`}>
        {f.left.map((n) => nodeBox("L", n.outcome, L.m.get(n.outcome)!, Math.max(ROW, n.strands.length * 12 + 8) + 20, n.strands.length))}
        {f.right.map((n) => nodeBox("R", n.outcome, R.m.get(n.outcome)!, Math.max(ROW, n.strands.length * 12 + 8) + 20, n.strands.length))}
        {paths.map(({ s, left, right }) => {
          const on = selected === s.key;
          const act = () => dispatch({ type: "select", key: s.key, file: s.mutant?.file });
          return (
            <g key={s.key} role="button" tabIndex={0} aria-label={label(s)} aria-pressed={on} onClick={act}
              onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); act(); } }}>
              <path className="hit" d={`${left} ${right.replace(/^M [^C]*/, "")}`} />
              <path className={`strand s-${OUTCOME_CLASS[s.weak.outcome]}${on ? " sel" : ""}`} d={left} />
              <path className={`strand s-${OUTCOME_CLASS[s.improved.outcome]}${on ? " sel" : ""}`} d={right} />
            </g>
          );
        })}
      </svg>
      <p className="muted">Zero-count outcome nodes are hidden here and listed in the transition matrix. Outcome codes shown: {OUTCOMES.filter((o) => f.left.some((n) => n.outcome === o) || f.right.some((n) => n.outcome === o)).join(", ")}.</p>
    </figure>
  );
}
