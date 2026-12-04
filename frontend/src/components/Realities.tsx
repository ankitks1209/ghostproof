// Parallel Realities: two by two. Original code (baseline results) and mutated code (exact mutation outcomes) in the
// weak and improved suites, with the measured execution records. No durations or diagnostics are invented.

import { CLASS_LABEL, OUTCOME_CLASS } from "../model/outcomes.ts";
import type { Selection } from "../model/selection.ts";
import { describeResult } from "../model/workbench.ts";
import type { Strand, Workbench } from "../model/workbench.ts";
import type { ExecutionResult, PhaseResult, Report } from "../report/types.ts";
import type { ReactNode } from "react";
import { Glyph } from "./Glyph.tsx";
import { Breakable } from "./Breakable.tsx";

type Suite = "weak" | "improved";

function Phases({ rows, caption }: { rows: PhaseResult[]; caption: string }) {
  if (!rows.length) return <p className="muted">No execution record: no test was run for this result.</p>;
  return (
    <table className="phases">
      <caption>{caption}</caption>
      <thead><tr><th scope="col">Collection</th><th scope="col">Setup</th><th scope="col">Call</th><th scope="col">Teardown</th></tr></thead>
      {rows.map((p) => (
        <tbody key={p.node_id}>
          <tr><th scope="colgroup" colSpan={4} className="node"><code><Breakable text={p.node_id} /></code></th></tr>
          <tr><td>{p.collection}</td><td>{p.setup}</td><td>{p.call}</td><td>{p.teardown}</td></tr>
        </tbody>
      ))}
    </table>
  );
}

function Record({ r, suite, label }: { r: ExecutionResult; suite: Suite; label: string }) {
  const failing = Array.isArray(r.detail["failed_node_ids"]) ? (r.detail["failed_node_ids"] as string[]) : [];
  return (
    <section aria-label={`${suite} execution record`}>
      <h3>{suite === "weak" ? "Weak" : "Improved"} suite: {label}</h3>
      <p>Outcome <code>{r.outcome}</code>{r.reason ? <>, reason: {r.reason}</> : null}{r.error_code ? <>, error code <code>{r.error_code}</code></> : null}.</p>
      {failing.length > 0 && <p>Failing tests: {failing.map((f) => <code key={f}><Breakable text={f} /></code>).reduce<ReactNode[]>((a, x, i) => (i ? [...a, ", ", x] : [x]), [])}</p>}
      {r.phase_results.length > 0 ? (
        <details className="phase-details">
          <summary>Measured phase results, {suite} suite ({r.phase_results.length} tests)</summary>
          <Phases rows={r.phase_results} caption={`Measured phase results, ${suite} suite`} />
        </details>
      ) : <Phases rows={r.phase_results} caption={`Measured phase results, ${suite} suite`} />}
    </section>
  );
}

export function Realities({ report, wb, sel }: { report: Report; wb: Workbench; sel: Selection }) {
  const cur: Strand | null = [...wb.strands, ...wb.challenges].find((s) => s.key === sel.strandKey) ?? null;
  if (!cur) return <div><h2>Parallel Realities</h2><p className="muted">Select a mutant to compare its recorded outcomes.</p></div>;
  const suites: Suite[] = sel.suite === "both" ? ["weak", "improved"] : [sel.suite];
  const base = (s: Suite) => report.evidence_payload.scenarios[s].requirements[cur.requirement].baseline;
  const baseClass = (o: string) => (o === "PASS" ? "detected" : o === "EMPTY_CLAIM" || o === "NOT_RUN" ? "not-executed" : "inconclusive");
  const baseNote = (s: Suite) => { const b = base(s); return `${report.evidence_payload.scenarios[s].requirements[cur.requirement].claim.length} claimed tests; ${b.samples.length} stability samples${b.reason ? `; ${b.reason}` : ""}`; };
  const mutNote = (r: ExecutionResult) => `${CLASS_LABEL[OUTCOME_CLASS[r.outcome]]}${r.reason ? `; ${r.reason}` : ""}`;
  const tile = (key: string, s: Suite, cls: "detected" | "survivor" | "inconclusive" | "not-executed", code: string, note: string, strong: boolean) => (
    <div key={key} className={`tile t-${cls}${sel.suite !== "both" && suites.includes(s) ? " sel" : ""}${strong ? " strong" : ""}`}>
      <span className="tl">{strong ? "Mutated code" : "Original code"} · {s === "weak" ? "weak suite" : "improved suite"}</span>
      <Glyph cls={cls} /><span className="outcome">{code}</span>
      <span className="note">{note}</span>
    </div>
  );
  return (
    <div className="realities-pane">
      <div className="panel-head"><h2>Parallel Realities</h2></div>
      <p className="muted who">{cur.requirement}, {cur.kind === "challenge" ? `predeclared controlled challenge ${cur.id}` : `mutant ${cur.id.slice(0, 15)}`}</p>
      <div className="pr-grid" aria-hidden="true">
        <span />
        <span className="colh">Weak suite</span><span className="colh">Improved suite</span>
        <span className="rowh">Original code<small>baseline results shared by the relevant claim</small></span>
        {(["weak", "improved"] as Suite[]).map((s) => tile(`b-${s}`, s, baseClass(base(s).outcome), base(s).outcome, baseNote(s), false))}
        <span className="rowh mutated">Mutated code<small>exact mutation outcome</small></span>
        {(["weak", "improved"] as Suite[]).map((s) => tile(`m-${s}`, s, OUTCOME_CLASS[cur[s].outcome], cur[s].outcome, mutNote(cur[s]), true))}
      </div>
      <div className="sr-only"><table className="realities">
        <caption>Original and mutated code in the weak and improved suites</caption>
        <thead><tr><th scope="col">Code</th><th scope="col">Weak suite</th><th scope="col">Improved suite</th></tr></thead>
        <tbody>
          <tr>
            <th scope="row">Original code: baseline results shared by the relevant claim</th>
            {(["weak", "improved"] as Suite[]).map((s) => <td key={`b-${s}`}>{base(s).outcome}. {baseNote(s)}</td>)}
          </tr>
          <tr>
            <th scope="row">Mutated code: exact mutation outcome</th>
            {(["weak", "improved"] as Suite[]).map((s) => <td key={`m-${s}`}>{cur[s].outcome}. {mutNote(cur[s])}</td>)}
          </tr>
        </tbody>
      </table></div>
      <div className="record">
        <h2>Execution record</h2>
        <p className="muted small">Measured phase states from the report. Elapsed times are not part of the evidence payload, so none are shown.</p>
        {suites.map((s) => <Record key={`r-${s}`} r={cur[s]} suite={s} label="mutated code" />)}
        {suites.map((s) => (
          <details key={`bl-${s}`} className="baseline">
            <summary>{s === "weak" ? "Weak" : "Improved"} suite: original code baseline (stability sampling)</summary>
            {base(s).samples.map((sm, i) => <Phases key={i} rows={sm.phase_results} caption={`Baseline sample ${i + 1}: ${sm.status}`} />)}
            {base(s).samples.length === 0 && <p className="muted">No baseline sample was run: {base(s).reason ?? base(s).outcome}.</p>}
          </details>
        ))}
      </div>
    </div>
  );
}
