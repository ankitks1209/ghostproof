// Equivalent accessible tables for every visualization. Plain semantic HTML.

import { CLASS_LABEL, OUTCOME_CLASS } from "../model/outcomes.ts";
import { buildFlow } from "../model/flow.ts";
import { describeResult } from "../model/workbench.ts";
import type { Strand, Workbench } from "../model/workbench.ts";
import type { Selection, SelectionAction } from "../model/selection.ts";
import type { Report } from "../report/types.ts";
import { OUTCOMES } from "../report/types.ts";

const sid = (s: Strand) => (s.kind === "challenge" ? s.id : s.id.slice(0, 15));

/** Equivalent of Mutation DNA and of the Lens marks: one row per strand with both suites' exact outcomes. */
export function StrandTable({ strands, sel, dispatch, caption }: { strands: Strand[]; sel: Selection; dispatch: (a: SelectionAction) => void; caption: string }) {
  return (
    <div className="table-scroll" tabIndex={0} role="region" aria-label={caption}>
      <table>
        <caption>{caption}</caption>
        <thead><tr><th scope="col">Requirement</th><th scope="col">Item</th><th scope="col">Symbol or label</th><th scope="col">Change</th>
          <th scope="col">Weak suite</th><th scope="col">Improved suite</th><th scope="col">Select</th></tr></thead>
        <tbody>
          {strands.map((s) => (
            <tr key={s.key} className={sel.strandKey === s.key ? "sel" : undefined}>
              <th scope="row">{s.requirement}</th>
              <td><code>{sid(s)}</code></td><td>{s.symbol}</td>
              <td>{s.mutant ? <code>{s.mutant.original_norm} becomes {s.mutant.replacement_norm}</code> : s.challenge?.description}</td>
              <td>{describeResult(s.weak)}: {CLASS_LABEL[OUTCOME_CLASS[s.weak.outcome]]}</td>
              <td>{describeResult(s.improved)}: {CLASS_LABEL[OUTCOME_CLASS[s.improved.outcome]]}</td>
              <td><button type="button" aria-pressed={sel.strandKey === s.key} aria-label={`Select ${s.requirement} ${sid(s)}`}
                onClick={() => dispatch({ type: "select", key: s.key, file: s.mutant?.file })}>{sel.strandKey === s.key ? "Selected" : "Select"}</button></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Equivalent of the Evidence Flow: weak outcome by improved outcome, counts and mutant ids. Zero cells are kept. */
export function TransitionMatrixTable({ strands }: { strands: Strand[] }) {
  const f = buildFlow(strands);
  const nonZero = f.matrix.filter((c) => c.count > 0);
  return (
    <div className="table-scroll" tabIndex={0} role="region" aria-label={`Transition matrix, ${f.total} strands`}>
      <table>
        <caption>Transition matrix: weak outcome to improved outcome for the same mutant ({f.total} strands, controlled challenge excluded)</caption>
        <thead><tr><th scope="col">Weak outcome</th><th scope="col">Improved outcome</th><th scope="col">Strands</th><th scope="col">Mutants</th></tr></thead>
        <tbody>
          {nonZero.map((c) => (
            <tr key={`${c.from}-${c.to}`}><th scope="row">{c.from}</th><td>{c.to}</td><td>{c.count}</td>
              <td>{c.strands.map((s) => `${s.requirement} ${sid(s)}`).join("; ")}</td></tr>
          ))}
        </tbody>
      </table>
      <details>
        <summary>All {OUTCOMES.length} by {OUTCOMES.length} cells, including zero counts</summary>
        <div className="table-scroll" tabIndex={0} role="region" aria-label="Full transition matrix"><table>
          <caption>Full matrix, rows are weak outcomes and columns are improved outcomes</caption>
          <thead><tr><th scope="col">Weak \ Improved</th>{OUTCOMES.map((o) => <th scope="col" key={o}>{o}</th>)}</tr></thead>
          <tbody>{OUTCOMES.map((from) => (
            <tr key={from}><th scope="row">{from}</th>{OUTCOMES.map((to) => <td key={to}>{f.matrix.find((c) => c.from === from && c.to === to)!.count}</td>)}</tr>
          ))}</tbody>
        </table></div>
      </details>
    </div>
  );
}

export function DiscardTable({ wb }: { wb: Workbench }) {
  return (
    <div className="table-scroll" tabIndex={0} role="region" aria-label="Discarded mutation candidates">
      <table>
        <caption>Discarded mutation candidates</caption>
        <thead><tr><th scope="col">Reason</th><th scope="col">Count</th></tr></thead>
        <tbody>{Object.entries(wb.discardCounts).map(([k, v]) => <tr key={k}><th scope="row">{k}</th><td>{v}</td></tr>)}</tbody>
      </table>
      {wb.discardRecords.length > 0 && <pre>{JSON.stringify(wb.discardRecords, null, 2)}</pre>}
    </div>
  );
}

export function ProvenanceTables({ report, hashVerified, contextNote }: { report: Report; hashVerified: boolean; contextNote: string }) {
  const m = report.run_metadata;
  const p = report.evidence_payload;
  const ci = p.comparable_inputs;
  const hashed: [string, string][] = [
    ["Evidence hash", report.evidence_hash],
    ["Hash verification", hashVerified ? "SHA-256 of the Canonical_JSON Evidence_Payload was recomputed in this browser and is equal" : "not verified"],
    ["Fixture", ci.fixture_id], ["Engine version", ci.engine_version], ["Schema version", ci.schema_version],
    ["Manifest digest", ci.manifest_digest], ["Production code digest", p.production_code_digest],
    ...Object.entries(ci.file_digests).map(([k, v]): [string, string] => [`File digest: ${k}`, v]),
    ...Object.entries(ci.runtime_versions).map(([k, v]): [string, string] => [`Runtime: ${k}`, v]),
    ["Fixture context", contextNote],
  ];
  const meta: [string, string][] = [
    ["Evidence source", m.evidence_source], ["Run id", m.run_id], ["Run status", m.run_status], ["Failure reason", m.failure ?? "none"],
    ["Started at", m.started_at], ["Finished at", m.finished_at],
    ["Elapsed", `between recorded timestamps ${m.started_at} and ${m.finished_at}`],
    ["Evaluated source revision", m.provenance.evaluated_source_revision], ["Environment label", m.provenance.environment_label],
    ["Python version", m.provenance.python_version], ["Operating system", m.provenance.os],
  ];
  const rows = (r: [string, string][]) => r.map(([k, v]) => <tr key={k}><th scope="row">{k}</th><td>{v}</td></tr>);
  return (
    <>
      <div className="table-scroll" tabIndex={0} role="region" aria-label="Evidence_Payload and its inputs"><table>
        <caption>Measured evidence: the hashed Evidence_Payload and its inputs</caption>
        <thead><tr><th scope="col">Field</th><th scope="col">Value</th></tr></thead><tbody>{rows(hashed)}</tbody>
      </table></div>
      <div className="table-scroll" tabIndex={0} role="region" aria-label="Run_Metadata"><table>
        <caption>Run_Metadata: recorded with the report but not covered by the evidence hash</caption>
        <thead><tr><th scope="col">Field</th><th scope="col">Value</th></tr></thead><tbody>{rows(meta)}</tbody>
      </table></div>
    </>
  );
}

export function LimitationsText({ report }: { report: Report }) {
  return (
    <section id="limitations" aria-labelledby="limits-h" tabIndex={-1}>
      <h2 id="limits-h">Limitations</h2>
      <p>{report.limitations_statement}</p>
      <ul>
        <li>Surviving mutants are not classified as equivalent or non-equivalent.</li>
        <li>Passing baseline samples do not establish the absence of flakiness.</li>
        <li>Requirement-associated does not prove requirement specificity.</li>
        <li>Test detection is not code coverage.</li>
        <li>Evidence hashing detects changes relative to reviewed inputs. It does not establish authenticity.</li>
        <li>Subprocesses and disposable copies give repeatability, not secure sandboxing.</li>
      </ul>
    </section>
  );
}
