// Repository Explorer: the actual verified fixture files and the requirement information declared for them.

import type { Selection, SelectionAction } from "../model/selection.ts";
import type { EvidenceView } from "../model/evidence.ts";
import { Breakable } from "./Breakable.tsx";
import { Icon } from "./Icon.tsx";

const ICON: Record<string, string> = { production: "braces", "weak-test": "flask", "improved-test": "flask", manifest: "file" };
import type { Workbench } from "../model/workbench.ts";

const ROLE: Record<string, string> = { production: "production code", "weak-test": "weak test suite", "improved-test": "improved test suite", manifest: "fixture manifest" };

export function Explorer({ ev, wb, sel, dispatch }: { ev: EvidenceView; wb: Workbench; sel: Selection; dispatch: (a: SelectionAction) => void }) {
  const ctx = ev.context;
  if (ctx.status !== "verified") {
    return (
      <div>
        <h2>Repository Explorer</h2>
        <p className="notice alert" role="note">Fixture files are not shown. {ctx.reasons.join("; ")}. The report itself is valid and fully available.</p>
      </div>
    );
  }
  const mutantsIn = (path: string) => wb.strands.filter((s) => s.mutant?.file === path).length;
  const fixtureId = ev.report.evidence_payload.comparable_inputs.fixture_id;
  return (
    <div className="explorer-body">
      <h2>Repository Explorer</h2>
      <p className="root mono">{fixtureId}/</p>
      <ul className="tree" aria-label="Fixture files">
        {ctx.list.map((f) => {
          const i = f.path.lastIndexOf("/");
          return (
            <li key={f.path}>
              <button type="button" aria-current={sel.file === f.path ? "true" : undefined} onClick={() => dispatch({ type: "file", file: f.path })}>
                <span className="ficon"><Icon name={ICON[f.role] ?? "file"} /></span><span className="path mono">{i >= 0 && <span className="dir">{f.path.slice(0, i + 1)}</span>}<span className="file">{f.path.slice(i + 1)}</span></span>
                <span className="role">{ROLE[f.role]}{f.role === "production" ? `, ${mutantsIn(f.path)} generated mutants` : ""}</span>
              </button>
            </li>
          );
        })}
      </ul>
      <h2>Requirements and associated symbols</h2>
      <dl className="reqs">
        {ctx.requirements.map((r) => (
          <div key={r.id}>
            <dt className="mono">{r.id}</dt>
            <dd>{r.text}
              <span className="syms">{ctx.associations.filter((a) => a.requirement_id === r.id).flatMap((a) => a.symbols).map((s) => <code key={s}><Breakable text={s} /></code>)}</span>
            </dd>
          </div>
        ))}
      </dl>
      <p className="muted small">Declared in the fixture manifest. {ctx.note}</p>
      <p className="muted small">Requirement association means the manifest links a symbol to a requirement. It does not prove the tests are specific to that requirement, and it is not code coverage.</p>
    </div>
  );
}
