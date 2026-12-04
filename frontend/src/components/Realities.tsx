// Parallel Realities: two by two. Original code (baseline results) and mutated code (exact mutation outcomes) in the
// weak and improved suites, with the measured execution records. No durations or diagnostics are invented.

import { CLASS_LABEL, OUTCOME_CLASS } from "../model/outcomes.ts";
import type { Selection } from "../model/selection.ts";
import { describeResult } from "../model/workbench.ts";
import type { Strand, Workbench } from "../model/workbench.ts";
import type { ExecutionResult, PhaseResult, Report } from "../report/types.ts";
import type { ReactNode } from "react";
import { Glyph } from "./Glyph.tsx";

type Suite = "weak" | "improved";

function Phases({ rows, caption }: { rows: PhaseResult[]; caption: string }) {
  if (!rows.length) return <p className="muted">No execution record: no test was run for this result.</p>;
  return (
    <div className="table-scroll">
      <table>
        <caption>{caption}</caption>
        <thead><tr><th scope="col">Test node</th><th scope="col">Collection</th><th scope="col">Setup</th><th scope="col">Call</th><th scope="col">Teardown</th></tr></thead>
        <tbody>{rows.map((p) => <tr key={p.node_id}><th scope="row"><code>{p.node_id}</code></th><td>{p.collection}</td><td>{p.setup}</td><td>{p.call}</td><td>{p.teardown}</td></tr>)}</tbody>
      </table>
    </div>
  );
}

function Record({ r, suite, label }: { r: ExecutionResult; suite: Suite; label: string }) {
  const failing = Array.isArray(r.detail["failed_node_ids"]) ? (r.detail["failed_node_ids"] as string[]) : [];
  return (
    <section aria-label={`${suite} execution record`}>
      <h3>{suite === "weak" ? "Weak" : "Improved"} suite: {label}</h3>
      <p>Outcome <code>{r.outcome}</code>{r.reason ? <>, reason: {r.reason}</> : null}{r.error_code ? <>, error code <code>{r.error_code}</code></> : null}.</p>
      {failing.length > 0 && <p>Failing tests: {failing.map((f) => <code key={f}>{f}</code>).reduce<ReactNode[]>((a, x, i) => (i ? [...a, ", ", x] : [x]), [])}</p>}
      <Phases rows={r.phase_results} caption={`Measured phase results, ${suite} suite`} />
    </section>
  );
}

export function Realities({ report, wb, sel }: { report: Report; wb: Workbench; sel: Selection }) {
  const cur: Strand | null = [...wb.strands, ...wb.challenges].find((s) => s.key === sel.strandKey) ?? null;
  if (!cur) return <div><h2>Parallel Realities</h2><p className="muted">Select a mutant to compare its recorded outcomes.</p></div>;
  const suites: Suite[] = sel.suite === "both" ? ["weak", "improved"] : [sel.suite];
  const base = (s: Suite) => report.evidence_payload.scenarios[s].requirements[cur.requirement].baseline;
  const cell = (r: ExecutionResult) => (
    <>
      <Glyph cls={OUTCOME_CLASS[r.outcome]} /> <span className="outcome">{r.outcome}</span>
      <div className="muted">{CLASS_LABEL[OUTCOME_CLASS[r.outcome]]}{r.reason ? `; ${r.reason}` : ""}</div>
    </>
  );
  return (
    <div>
      <h2>Parallel Realities</h2>
      <p className="muted">{cur.requirement}, {cur.kind === "challenge" ? `predeclared controlled challenge ${cur.id}` : `mutant ${cur.id.slice(0, 15)}`}</p>
      <div className="table-scroll">
        <table className="realities">
          <caption>Original and mutated code in the weak and improved suites</caption>
          <thead><tr><th scope="col">Code</th><th scope="col">Weak suite</th><th scope="col">Improved suite</th></tr></thead>
          <tbody>
            <tr>
              <th scope="row">Original code: baseline results shared by the relevant claim</th>
              {(["weak", "improved"] as Suite[]).map((s) => {
                const b = base(s);
                return (
                  <td key={`b-${s}`} className={suites.includes(s) ? "sel" : undefined}>
                    <Glyph cls={b.outcome === "PASS" ? "detected" : b.outcome === "EMPTY_CLAIM" || b.outcome === "NOT_RUN" ? "not-executed" : "inconclusive"} />{" "}<span className="outcome">{b.outcome}</span>
                    <div className="muted">{report.evidence_payload.scenarios[s].requirements[cur.requirement].claim.length} claimed tests; {b.samples.length} stability samples{b.reason ? `; ${b.reason}` : ""}</div>
                  </td>
                );
              })}
            </tr>
            <tr>
              <th scope="row">Mutated code: exact mutation outcome</th>
              {(["weak", "improved"] as Suite[]).map((s) => <td key={`m-${s}`} className={suites.includes(s) ? "sel" : undefined}>{cell(cur[s])}</td>)}
            </tr>
          </tbody>
        </table>
      </div>
      <div className="record">
        <h2>Execution record</h2>
        <p className="muted">Measured phase states from the report. Elapsed times are not part of the evidence payload, so none are shown.</p>
        {suites.map((s) => <Record key={`r-${s}`} r={cur[s]} suite={s} label="mutated code" />)}
        {suites.map((s) => (
          <section key={`bl-${s}`} aria-label={`${s} baseline record`}>
            <h3>{s === "weak" ? "Weak" : "Improved"} suite: original code baseline (stability sampling)</h3>
            {base(s).samples.map((sm, i) => <Phases key={i} rows={sm.phase_results} caption={`Baseline sample ${i + 1}: ${sm.status}`} />)}
            {base(s).samples.length === 0 && <p className="muted">No baseline sample was run: {base(s).reason ?? base(s).outcome}.</p>}
          </section>
        ))}
      </div>
    </div>
  );
}
