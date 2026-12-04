// Evidence Flow: same mutant, two suites. Hand-written SVG. One logical strand per mutant and associated requirement,
// left half styled by the weak outcome, right half by the improved outcome. It shows no chronology, coverage or causation.
// The transition matrix table below it carries the same data.

import { OUTCOME_CLASS } from "../model/outcomes.ts";
import { buildFlow } from "../model/flow.ts";
import type { Strand } from "../model/workbench.ts";
import type { Selection, SelectionAction } from "../model/selection.ts";
import { OUTCOMES } from "../report/types.ts";

const SP = 18;          // distance between strands attached to one node
const GAP = 12;         // distance between nodes in one column

type Node = { outcome: string; strands: Strand[] };

/** Break a code at underscores so no word is cut mid-token (vertical layout only). */
function wrapCode(code: string, max: number): string[] {
  if (code.length <= max) return [code];
  const parts = code.split("_");
  const out: string[] = [];
  let cur = "";
  for (const p of parts) {
    const next = cur ? `${cur}_${p}` : p;
    if (next.length + 1 > max && cur) { out.push(`${cur}_`); cur = p; } else cur = next;
  }
  if (cur) out.push(cur);
  return out;
}

export function FlowGraph({ strands, sel, dispatch, vertical, title }: { strands: Strand[]; sel: Selection; dispatch: (a: SelectionAction) => void; vertical: boolean; title: string }) {
  const f = buildFlow(strands);
  if (!strands.length) return <p className="muted">No strands to draw.</p>;

  // Layout in logical coordinates: u runs across (weak to improved), v runs along the stacks of nodes.
  const NODE_T = vertical ? 60 : 176;                       // node thickness along u
  const extent = (n: Node) => vertical ? Math.max(120, n.strands.length * SP + 16) : Math.max(52, n.strands.length * SP + 20);
  const stack = (nodes: Node[]) => {
    const m = new Map<string, { v0: number; ext: number }>();
    let v = 0;
    for (const n of nodes) { const ext = extent(n); m.set(n.outcome, { v0: v, ext }); v += ext + GAP; }
    return { m, total: Math.max(0, v - GAP) };
  };
  const L = stack(f.left), R = stack(f.right);
  const along = Math.max(L.total, R.total, vertical ? 358 : 0);
  const offL = (along - L.total) / 2, offR = (along - R.total) / 2;
  const LABEL = 26;                                          // room for the column heading
  const UL = vertical ? LABEL + NODE_T : NODE_T;             // inner edge of the weak nodes
  const SPAN_U = vertical ? 150 : 400;                       // distance between the two node columns
  const UR = UL + SPAN_U;                                    // inner edge of the improved nodes
  const UM = (UL + UR) / 2;
  const totalU = vertical ? UR + NODE_T + LABEL : UR + NODE_T;
  const top = vertical ? 0 : LABEL;
  const P = (u: number, v: number) => (vertical ? `${v} ${u}` : `${u} ${v + top}`);
  const width = vertical ? along : totalU;
  const height = vertical ? totalU : along + LABEL;

  const slotsL = new Map<string, number>(), slotsR = new Map<string, number>();
  const attach = (nodes: Map<string, { v0: number; ext: number }>, off: number, node: Node, i: number) => {
    const g = nodes.get(node.outcome)!;
    const n = node.strands.length;
    return off + g.v0 + g.ext / 2 + (i - (n - 1) / 2) * SP;
  };
  const paths = strands.map((s) => {
    const li = f.left.find((n) => n.outcome === s.weak.outcome)!;
    const ri = f.right.find((n) => n.outcome === s.improved.outcome)!;
    const a = slotsL.get(li.outcome) ?? 0; slotsL.set(li.outcome, a + 1);
    const b = slotsR.get(ri.outcome) ?? 0; slotsR.set(ri.outcome, b + 1);
    const v1 = attach(L.m, offL, li, a), v2 = attach(R.m, offR, ri, b);
    const vm = (v1 + v2) / 2;
    const k = SPAN_U / 4;
    const left = `M ${P(UL, v1)} C ${P(UL + k, v1)} ${P(UM - k, vm)} ${P(UM, vm)}`;
    const right = `M ${P(UM, vm)} C ${P(UM + k, vm)} ${P(UR - k, v2)} ${P(UR, v2)}`;
    return { s, left, right };
  });

  const nodeBox = (side: "L" | "R", n: Node) => {
    const g = (side === "L" ? L : R).m.get(n.outcome)!;
    const off = side === "L" ? offL : offR;
    const v0 = off + g.v0;
    const u0 = side === "L" ? UL - NODE_T : UR;
    const count = `${n.strands.length} ${n.strands.length === 1 ? "strand" : "strands"}`;
    if (!vertical) {
      return (
        <g key={`${side}-${n.outcome}`} className="node">
          <rect x={u0} y={v0 + top} width={NODE_T} height={g.ext} />
          <text x={u0 + 10} y={v0 + top + g.ext / 2 - 3} className="code">{n.outcome}</text>
          <text x={u0 + 10} y={v0 + top + g.ext / 2 + 13} className="count">{count}</text>
        </g>
      );
    }
    const lines = wrapCode(n.outcome, Math.floor((g.ext - 8) / 7.2));
    const cx = v0 + g.ext / 2;
    const y0 = u0 + (NODE_T - (lines.length + 1) * 16) / 2 + 12;
    return (
      <g key={`${side}-${n.outcome}`} className="node">
        <rect x={v0} y={u0} width={g.ext} height={NODE_T} />
        {lines.map((l, i) => <text key={i} x={cx} y={y0 + i * 16} textAnchor="middle" className="code">{l}</text>)}
        <text x={cx} y={y0 + lines.length * 16} textAnchor="middle" className="count">{count}</text>
      </g>
    );
  };
  const selected = sel.strandKey;
  const label = (s: Strand) => `${s.requirement} ${s.kind === "challenge" ? s.id : s.id.slice(0, 15)}: weak ${s.weak.outcome}, improved ${s.improved.outcome}`;
  return (
    <figure className="flow" style={{ margin: 0 }}>
      <figcaption className="muted small"><strong>{title}</strong>. Each line is one mutant for one requirement. {vertical ? "Top: weak outcome. Bottom: improved outcome." : "Left half: weak outcome. Right half: improved outcome."} Line style carries the outcome class: solid detected, dashed survivor, wavy-dotted inconclusive, sparse dots not executed.</figcaption>
      <svg viewBox={`0 0 ${width} ${height}`} className={vertical ? "v" : "h"} role="group" aria-label={`${title}: ${strands.length} strands`}>
        {vertical ? (
          <>
            <text x={0} y={14} className="colh">Weak suite</text>
            <text x={0} y={height - 8} className="colh">Improved suite</text>
          </>
        ) : (
          <>
            <text x={0} y={14} className="colh">Weak suite</text>
            <text x={width} y={14} textAnchor="end" className="colh">Improved suite</text>
          </>
        )}
        {f.left.map((n) => nodeBox("L", n))}
        {f.right.map((n) => nodeBox("R", n))}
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
      <p className="muted small flow-note">Zero-count outcome nodes are hidden here and listed in the transition matrix. Outcome codes shown: {OUTCOMES.filter((o) => f.left.some((n) => n.outcome === o) || f.right.some((n) => n.outcome === o)).join(", ")}.</p>
    </figure>
  );
}
