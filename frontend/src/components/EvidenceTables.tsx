// Accessible data tables for a validated Report. Plain semantic HTML: every table has a caption and header
// scopes, and outcomes are text, never color alone. No visual design is applied here (Task 14 decides it).

import { useEffect, useState } from "react";
import { Icon } from "./Icon.tsx";
import { OUTCOMES } from "../report/types.ts";
import type { Challenge, ExecutionResult, Mutant, Report } from "../report/types.ts";
import { reconstructMutatedFile } from "../report/snapshot.ts";
import type { Snapshot, SnapshotResult } from "../report/snapshot.ts";

type Scenario = "weak" | "improved";
const SCENARIOS: Scenario[] = ["weak", "improved"];

export function EvidenceSourceBadge({ report }: { report: Report }) {
  const m = report.run_metadata;
  const p = m.provenance;
  return m.evidence_source === "recorded" ? (
    <p role="status">
      <strong>Recorded evidence</strong>: recorded {m.finished_at}, environment {p.environment_label}, source revision{" "}
      <code>{p.evaluated_source_revision}</code>. Shown without any Backend request.
    </p>
  ) : (
    <p role="status">
      <strong>Live run</strong>: run <code>{m.run_id}</code>, started {m.started_at}.
    </p>
  );
}

export function ProvenanceTable({ report }: { report: Report }) {
  const m = report.run_metadata;
  const ci = report.evidence_payload.comparable_inputs;
  const rows: [string, string][] = [
    ["Evidence source", m.evidence_source], ["Run status", m.run_status], ["Failure reason", m.failure ?? "none"],
    ["Started at", m.started_at], ["Finished at", m.finished_at],
    ["Elapsed time", `between recorded timestamps ${m.started_at} and ${m.finished_at}`],
    ["Evaluated source revision", m.provenance.evaluated_source_revision], ["Environment label", m.provenance.environment_label],
    ["Python version", m.provenance.python_version], ["Operating system", m.provenance.os],
    ["Evidence hash (SHA-256 of the Evidence_Payload)", report.evidence_hash],
    ["Fixture", ci.fixture_id], ["Engine version", ci.engine_version], ["Schema version", ci.schema_version],
    ["Manifest digest", ci.manifest_digest], ["Production code digest", report.evidence_payload.production_code_digest],
    ...Object.entries(ci.runtime_versions).map(([k, v]): [string, string] => [`Runtime version: ${k}`, v]),
  ];
  return (
    <div className="table-scroll" tabIndex={0} role="region" aria-label={"Provenance and comparable inputs"}>
    <table>
      <caption>Provenance and comparable inputs</caption>
      <thead><tr><th scope="col">Field</th><th scope="col">Value</th></tr></thead>
      <tbody>{rows.map(([k, v]) => <tr key={k}><th scope="row">{k}</th><td>{v}</td></tr>)}</tbody>
    </table>
    </div>
  );
}

export function Limitations({ report }: { report: Report }) {
  return (
    <section aria-labelledby="limits-h">
      <h3 id="limits-h">Limitations</h3>
      <p>{report.limitations_statement}</p>
      <p>The Evidence_Hash identifies the content of the Evidence_Payload. It does not prove authenticity or correctness.</p>
    </section>
  );
}

export function RequirementSummaryTable({ report }: { report: Report }) {
  const payload = report.evidence_payload;
  const reqs = Object.keys(payload.scenarios.weak.requirements).sort();
  return (
    <div className="table-scroll" tabIndex={0} role="region" aria-label={"Generated-mutant outcomes per requirement"}>
    <table>
      <caption>Generated-mutant outcomes per requirement and test suite (the predeclared controlled challenge is not counted here)</caption>
      <thead>
        <tr>
          <th scope="col">Requirement</th><th scope="col">Suite</th><th scope="col">Claimed tests</th>
          <th scope="col">Baseline</th><th scope="col">Adequacy (killed of conclusive)</th><th scope="col">Planned mutants</th>
          {OUTCOMES.map((o) => <th scope="col" key={o}>{o}</th>)}
          <th scope="col">Analysis</th>
        </tr>
      </thead>
      <tbody>
        {reqs.flatMap((r) => SCENARIOS.map((s) => {
          const ev = payload.scenarios[s].requirements[r];
          const a = ev.summary.adequacy;
          return (
            <tr key={`${r}-${s}`}>
              <th scope="row">{r}</th><td>{s}</td><td>{ev.claim.length}</td><td>{ev.baseline.outcome}</td>
              <td>{a === "N/A" ? "N/A" : `${a.killed} of ${a.conclusive}`}</td><td>{ev.summary.planned_mutants}</td>
              {OUTCOMES.map((o) => <td key={o}>{ev.summary.counts[o]}</td>)}
              <td>{ev.summary.incomplete_analysis ? "Incomplete analysis" : "Complete"}</td>
            </tr>
          );
        }))}
      </tbody>
    </table>
    </div>
  );
}

export function IncompleteNotice({ report }: { report: Report }) {
  const pairs: string[] = [];
  for (const s of SCENARIOS) {
    for (const [r, ev] of Object.entries(report.evidence_payload.scenarios[s].requirements)) {
      if (ev.summary.incomplete_analysis) pairs.push(`${s} / ${r}`);
    }
  }
  return pairs.length ? <p role="alert">Incomplete analysis for: {pairs.join(", ")}.</p> : <p>No incomplete analysis: every generated mutant and the challenge has a conclusive outcome.</p>;
}

function outcomeCell(res: ExecutionResult) {
  return res.reason ? `${res.outcome} (${res.reason})` : res.outcome;
}

export function MutantTable({ report }: { report: Report }) {
  const p = report.evidence_payload;
  const rows: { req: string; m: Mutant }[] = [];
  for (const m of p.mutation.inventory) for (const r of m.requirement_ids) rows.push({ req: r, m });
  rows.sort((a, b) => (a.req < b.req ? -1 : a.req > b.req ? 1 : 0));
  return (
    <div className="table-scroll" tabIndex={0} role="region" aria-label={"Generated mutants and their outcomes"}>
    <table>
      <caption>Generated mutants (requirement-associated) and their outcomes in each test suite</caption>
      <thead>
        <tr><th scope="col">Requirement</th><th scope="col">Mutant</th><th scope="col">Family</th><th scope="col">Original</th>
          <th scope="col">Replacement</th><th scope="col">weak suite</th><th scope="col">improved suite</th></tr>
      </thead>
      <tbody>
        {rows.map(({ req, m }) => (
          <tr key={`${req}-${m.mutant_id}`}>
            <th scope="row">{req}</th><td><code>{m.mutant_id.slice(0, 15)}</code></td><td>{m.family}</td>
            <td><code>{m.original_norm}</code></td><td><code>{m.replacement_norm}</code></td>
            <td>{outcomeCell(p.scenarios.weak.requirements[req].mutant_results[m.mutant_id])}</td>
            <td>{outcomeCell(p.scenarios.improved.requirements[req].mutant_results[m.mutant_id])}</td>
          </tr>
        ))}
      </tbody>
    </table>
    </div>
  );
}

export function ComparisonTables({ report }: { report: Report }) {
  const p = report.evidence_payload;
  const label = (id: string) => `${id.slice(0, 15)} (${p.mutation.inventory.find((m) => m.mutant_id === id)?.replacement_norm ?? ""})`;
  const lists: [keyof (typeof p.comparisons)[string], string][] = [
    ["weak_survived_improved_killed", "SURVIVED in the weak suite and KILLED in the improved suite"],
    ["weak_killed_improved_survived", "KILLED in the weak suite and SURVIVED in the improved suite"],
    ["improved_survived", `SURVIVED in the improved suite (${p.labels["survivor"]})`],
  ];
  return (
    <div className="table-scroll" tabIndex={0} role="region" aria-label={"Weak versus improved by outcome pair"}>
    <table>
      <caption>Weak versus improved: mutants listed by outcome pair</caption>
      <thead><tr><th scope="col">Requirement</th><th scope="col">Outcome pair</th><th scope="col">Count</th><th scope="col">Mutants</th></tr></thead>
      <tbody>
        {Object.keys(p.comparisons).sort().flatMap((r) => lists.map(([k, text]) => (
          <tr key={`${r}-${k}`}>
            <th scope="row">{r}</th><td>{text}</td><td>{p.comparisons[r][k].length}</td>
            <td>{p.comparisons[r][k].length ? p.comparisons[r][k].map(label).join("; ") : "none"}</td>
          </tr>
        )))}
      </tbody>
    </table>
    </div>
  );
}

export function ControlledChallengeTable({ report }: { report: Report }) {
  const p = report.evidence_payload;
  return (
    <div className="table-scroll" tabIndex={0} role="region" aria-label={"Controlled challenge"}>
    <table>
      <caption>{p.labels["controlled_challenge"]} (reported separately from generated mutants)</caption>
      <thead><tr><th scope="col">Challenge</th><th scope="col">Requirement</th><th scope="col">Description</th>
        <th scope="col">Modified file SHA-256</th><th scope="col">weak suite</th><th scope="col">improved suite</th></tr></thead>
      <tbody>
        {p.controlled_challenges.map((c: Challenge) => (
          <tr key={c.challenge_id}>
            <th scope="row">{c.challenge_id}</th><td>{c.requirement_id}</td><td>{c.description}</td>
            <td><code>{c.source_sha256 ?? "not available"}</code></td>
            <td>{outcomeCell(p.scenarios.weak.requirements[c.requirement_id].challenge_results[c.challenge_id])}</td>
            <td>{outcomeCell(p.scenarios.improved.requirements[c.requirement_id].challenge_results[c.challenge_id])}</td>
          </tr>
        ))}
      </tbody>
    </table>
    </div>
  );
}

/** Changed lines for every mutant. The whole-file view appears only when verified fixture context rebuilds a file that hashes to mutant_source_sha256. */
export function MutantDiffs({ report, snapshot }: { report: Report; snapshot: Snapshot | null }) {
  return (
    <section aria-labelledby="diffs-h">
      <h3 id="diffs-h">Mutant source differences</h3>
      <p>{snapshot ? "Verified fixture context is available." : "Fixture context is not verified, so only the changed lines are shown."}</p>
      {report.evidence_payload.mutation.inventory.map((m) => <MutantDiff key={m.mutant_id} m={m} snapshot={snapshot} />)}
    </section>
  );
}

function MutantDiff({ m, snapshot }: { m: Mutant; snapshot: Snapshot | null }) {
  const [whole, setWhole] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    if (snapshot) void reconstructMutatedFile(snapshot, m).then((t) => { if (live) setWhole(t); });
    return () => { live = false; };
  }, [m, snapshot]);
  return (
    <details>
      <summary><code>{m.mutant_id.slice(0, 15)}</code>: {m.family}, {m.file} line {m.diff.first_line}</summary>
      <div className="table-scroll" tabIndex={0} role="region" aria-label={`Changed lines of ${m.mutant_id}`}>
      <table>
        <caption>Changed lines of {m.mutant_id}</caption>
        <thead><tr><th scope="col">Version</th><th scope="col">Source (starting at line {m.diff.first_line})</th></tr></thead>
        <tbody>
          <tr><th scope="row">Original</th><td><pre>{m.diff.original_lines.join("\n")}</pre></td></tr>
          <tr><th scope="row">Mutated</th><td><pre>{m.diff.mutated_lines.join("\n")}</pre></td></tr>
        </tbody>
      </table>
      </div>
      {whole !== null && <><p>Whole mutated file (rebuilt from verified context; its SHA-256 equals mutant_source_sha256):</p><pre>{whole}</pre></>}
    </details>
  );
}

export function DownloadReportButton({ bytes, filename }: { bytes: Uint8Array; filename: string }) {
  const onClick = () => {
    const url = URL.createObjectURL(new Blob([bytes as BlobPart], { type: "application/json" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  };
  return <button type="button" onClick={onClick} aria-label={`Download JSON: ${filename}, the exact Canonical_JSON bytes`}><Icon name="down" />Download JSON</button>;
}

export function SnapshotStatus({ snapshot }: { snapshot: SnapshotResult | null }) {
  if (!snapshot) return null;
  return snapshot.verified
    ? <p>Fixture context: verified against the report's recorded digests (consistency check, not proof of authenticity).</p>
    : <p role="alert">Fixture context withheld: {snapshot.problems.join("; ")}. The report itself is still valid.</p>;
}
