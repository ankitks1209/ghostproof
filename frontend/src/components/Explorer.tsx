// Repository Explorer: the actual verified fixture files and the requirement information declared for them.

import type { Selection, SelectionAction } from "../model/selection.ts";
import type { EvidenceView } from "../model/evidence.ts";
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
  return (
    <div>
      <h2>Repository Explorer</h2>
      <p className="muted">{ctx.note}</p>
      <ul className="tree" aria-label="Fixture files">
        {ctx.list.map((f) => (
          <li key={f.path}>
            <button type="button" aria-current={sel.file === f.path ? "true" : undefined} onClick={() => dispatch({ type: "file", file: f.path })}>
              <span className="mono">{f.path}</span>
              <span className="role">{ROLE[f.role]}{f.role === "production" ? `, ${mutantsIn(f.path)} generated mutants` : ""}</span>
            </button>
          </li>
        ))}
      </ul>
      <h2>Requirements and associated symbols</h2>
      <table>
        <caption>Declared in the fixture manifest</caption>
        <thead><tr><th scope="col">Requirement</th><th scope="col">Text</th><th scope="col">Associated symbols</th></tr></thead>
        <tbody>
          {ctx.requirements.map((r) => (
            <tr key={r.id}><th scope="row">{r.id}</th><td>{r.text}</td>
              <td>{ctx.associations.filter((a) => a.requirement_id === r.id).flatMap((a) => a.symbols).map((s) => <div key={s}><code>{s}</code></div>)}</td></tr>
          ))}
        </tbody>
      </table>
      <p className="muted">Requirement association means the manifest links a symbol to a requirement. It does not prove the tests are specific to that requirement, and it is not code coverage.</p>
    </div>
  );
}
