// Mutation DNA: outcomes by suite. Real buttons in a CSS grid, two rows (Weak, Improved), mutants grouped by qualified
// symbol in inventory order, the predeclared controlled challenge after a labelled divider. Previews show data only.

import { useState } from "react";
import type { ReactElement } from "react";
import { CLASS_LABEL, OUTCOME_CLASS } from "../model/outcomes.ts";
import { describeResult } from "../model/workbench.ts";
import type { Strand, Workbench } from "../model/workbench.ts";
import type { Selection, SelectionAction, SuiteMode } from "../model/selection.ts";
import { Glyph } from "./Glyph.tsx";

const COLLAPSE_OVER = 40;
const short = (id: string) => id.slice(0, 15);

export function strandLabel(s: Strand): string {
  const what = s.kind === "challenge" ? `predeclared controlled challenge ${s.id}` : `mutant ${short(s.id)}${s.mutant ? `, ${s.mutant.original_norm} replaced by ${s.mutant.replacement_norm}` : ""}`;
  return `${s.requirement}, ${what}`;
}

function cellLabel(s: Strand, suite: "weak" | "improved"): string {
  const r = s[suite];
  return `${suite} suite: ${describeResult(r)}, ${CLASS_LABEL[OUTCOME_CLASS[r.outcome]]}. ${strandLabel(s)}`;
}

export function Dna({ wb, sel, dispatch }: { wb: Workbench; sel: Selection; dispatch: (a: SelectionAction) => void }) {
  const [preview, setPreview] = useState("");
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const groups = wb.groups(sel.requirement);
  const showCc = wb.challenges.filter((c) => sel.requirement === "all" || c.requirement === sel.requirement);
  let col = 2;
  const head = (symbol: string) => { const i = symbol.lastIndexOf("."); return i < 0 ? <span className="m">{symbol}</span> : <><span className="c">{symbol.slice(0, i + 1)}</span><span className="m">{symbol.slice(i + 1)}</span></>; };
  const cells: ReactElement[] = [];
  const thread = (s: Strand, c: number, start: boolean) => (
    <div key={`t-${s.key}`} className={`thread ${OUTCOME_CLASS[s.weak.outcome] === OUTCOME_CLASS[s.improved.outcome] ? "t-same" : "t-changed"}${start ? " gstart" : ""}${sel.strandKey === s.key ? " on" : ""}`} style={{ gridColumn: c, gridRow: 3 }} aria-hidden="true" />
  );
  const pick = (s: Strand) => dispatch({ type: "select", key: s.key, file: s.mutant?.file ?? sel.file });
  const cell = (s: Strand, suite: "weak" | "improved", c: number, start = false) => (
    <button key={`${s.key}-${suite}`} type="button" className={`cell${start ? " gstart" : ""}`} style={{ gridColumn: c, gridRow: suite === "weak" ? 2 : 4 }}
      aria-pressed={sel.strandKey === s.key} aria-label={cellLabel(s, suite)} onClick={() => pick(s)}
      onMouseEnter={() => setPreview(cellLabel(s, suite))} onMouseLeave={() => setPreview("")}
      onFocus={() => setPreview(cellLabel(s, suite))} onBlur={() => setPreview("")}>
      <Glyph cls={OUTCOME_CLASS[s[suite].outcome]} />
    </button>
  );
  for (const g of groups) {
    const collapsed = g.strands.length > COLLAPSE_OVER && !expanded.has(g.symbol);
    if (collapsed) {
      const tally = (suite: "weak" | "improved") => {
        const t: Record<string, number> = {};
        for (const s of g.strands) t[s[suite].outcome] = (t[s[suite].outcome] ?? 0) + 1;
        return Object.entries(t).map(([k, v]) => `${k} ${v}`).join(", ");
      };
      cells.push(
        <div key={`h-${g.symbol}`} className="group-head gstart" style={{ gridColumn: `${col} / span 4`, gridRow: 1 }} title={g.symbol}>{head(g.symbol)}<span className="n"> ({g.strands.length})</span></div>,
        <button key={`x-${g.symbol}`} type="button" className="gstart" style={{ gridColumn: `${col} / span 4`, gridRow: "2 / span 3" }}
          aria-expanded="false" onClick={() => setExpanded(new Set(expanded).add(g.symbol))}>
          Show {g.strands.length} mutants. Weak: {tally("weak")}. Improved: {tally("improved")}.
        </button>,
      );
      col += 4;
      continue;
    }
    cells.push(<div key={`h-${g.symbol}`} className="group-head gstart" style={{ gridColumn: `${col} / span ${g.strands.length}`, gridRow: 1 }} title={g.symbol}>{head(g.symbol)}</div>);
    g.strands.forEach((s, i) => { cells.push(cell(s, "weak", col, i === 0), thread(s, col, i === 0), cell(s, "improved", col, i === 0)); col++; });
  }
  if (showCc.length) {
    cells.push(<div key="divider" className="divider" style={{ gridColumn: col, gridRow: "1 / span 4" }} aria-hidden="true" />);
    col++;
    cells.push(<div key="cc-h" className="group-head" style={{ gridColumn: `${col} / span ${showCc.length + 3}`, gridRow: 1 }}><span className="c">predeclared</span><span className="m">controlled<br />challenge</span></div>);
    for (const s of showCc) { cells.push(cell(s, "weak", col), thread(s, col, false), cell(s, "improved", col)); col++; }
  }

  const visible = wb.counts.filter((c) => sel.requirement === "all" || c.requirement === sel.requirement);
  return (
    <div className="dna-wrap region" id="region-dna" tabIndex={-1} aria-label="Mutation DNA" role="region">
      <div className="dna-main">
        <div className="dna-head">
          <h2>Mutation DNA<span className="sub"> outcomes by suite</span></h2>
          <div className="dna-controls">
            <label className="field">Requirement
              <select value={sel.requirement} onChange={(e) => dispatch({ type: "requirement", requirement: e.target.value })}>
                <option value="all">All requirements</option>
                {wb.requirements.map((r) => <option key={r} value={r}>{r}</option>)}
              </select>
            </label>
            <fieldset className="seg" role="radiogroup" aria-label="Suite">
              <legend>Suite</legend>
              {(["weak", "both", "improved"] as SuiteMode[]).map((x) => (
                <label key={x}><input type="radio" name="suite" value={x} checked={sel.suite === x} onChange={() => dispatch({ type: "suite", suite: x })} />{x === "weak" ? "Weak" : x === "both" ? "Both" : "Improved"}</label>
              ))}
            </fieldset>
          </div>
        </div>
        <div className="dna-scroll">
          <div className="dna" role="group" aria-label="Mutation DNA, outcomes by suite, one column per mutant">
            <div className="row-label" style={{ gridColumn: 1, gridRow: 2 }}>Weak</div>
            <div className="row-label" style={{ gridColumn: 1, gridRow: 4 }}>Improved</div>
            {cells}
          </div>
        </div>
        <p className="preview" aria-hidden="true">{preview || "Select a column to inspect it. Previews only repeat recorded results."}</p>
        <ul className="legend" aria-label="Glyph key">
            <li><Glyph cls="detected" /> KILLED: detected by the claimed tests</li>
            <li><Glyph cls="survivor" /> SURVIVED: not detected by the claimed tests</li>
            <li><Glyph cls="inconclusive" /> inconclusive (exact code in the name and table)</li>
            <li><Glyph cls="not-executed" /> not executed (NOT_RUN or EMPTY_CLAIM)</li>
          </ul>

      </div>
      <div className="summary">
        <details className="adequacy-details">
          <summary>Per-requirement counts and adequacy (table)</summary>
        <div className="table-scroll" tabIndex={0} role="region" aria-label="Adequacy by requirement and suite">
          <table className="adequacy">
            <caption>Per requirement, excluding the controlled challenge. {wb.uniqueMutants} unique generated mutants ({wb.counts.map((c) => `${c.requirement}: ${c.planned}`).join(", ")}).</caption>
            <thead><tr><th scope="col">Requirement, suite</th><th scope="col">Baseline</th><th scope="col">KILLED</th><th scope="col">SURVIVED</th><th scope="col">Adequacy</th><th scope="col">Analysis</th></tr></thead>
            <tbody>
              {visible.map((c) => (["weak", "improved"] as const).map((suite) => {
                const x = c.perSuite[suite];
                const inconclusive = Object.entries(x.counts).filter(([k, v]) => v > 0 && OUTCOME_CLASS[k as keyof typeof OUTCOME_CLASS] !== "detected" && OUTCOME_CLASS[k as keyof typeof OUTCOME_CLASS] !== "survivor");
                return (
                  <tr key={`${c.requirement}-${suite}`}>
                    <th scope="row">{c.requirement}, {suite}</th>
                    <td>{x.baseline}</td><td>{x.counts.KILLED}</td><td>{x.counts.SURVIVED}</td>
                    <td>{x.adequacy === "N/A" ? "N/A" : `${x.adequacy.killed} of ${x.adequacy.conclusive}`}</td>
                    <td>{x.incomplete ? `incomplete analysis (${inconclusive.map(([k, v]) => `${k} ${v}`).join(", ") || "challenge result inconclusive"})` : "analysis complete"}</td>
                  </tr>
                );
              }))}
            </tbody>
          </table>
        </div>
        <p className="muted small">
          Discarded mutants: {Object.entries(wb.discardCounts).map(([k, v]) => `${k} ${v}`).join(", ")}.
          {wb.discardRecords.length ? ` Reasons are listed in the tables.` : " Nothing was discarded."}
        </p>
        </details>
      </div>
    </div>
  );
}
