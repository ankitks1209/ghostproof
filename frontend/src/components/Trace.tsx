// Requirement, code change, measured outcomes and the exact detecting tests for the selected mutant, in one trace.
// Measured facts come from the validated Report and the verified fixture manifest. The closing explanation is
// labelled illustrative: it is not a measurement.

import type { EvidenceView } from "../model/evidence.ts";
import { CLASS_LABEL, OUTCOME_CLASS } from "../model/outcomes.ts";
import type { Strand } from "../model/workbench.ts";
import type { ExecutionResult } from "../report/types.ts";
import { Breakable } from "./Breakable.tsx";
import { Chip, Mark, diffParts } from "./Counterfactual.tsx";

const failing = (r: ExecutionResult): string[] => (Array.isArray(r.detail["failed_node_ids"]) ? (r.detail["failed_node_ids"] as string[]) : []);

export function Trace({ ev, cur }: { ev: EvidenceView; cur: Strand }) {
  const ctx = ev.context;
  const req = ctx.status === "verified" ? ctx.requirements.find((r) => r.id === cur.requirement) : undefined;
  const d = diffParts(cur);
  const source = ev.origin === "recorded" ? "Recorded evidence" : "Live run";
  const wf = failing(cur.weak), imf = failing(cur.improved);
  const weakMissed = OUTCOME_CLASS[cur.weak.outcome] === "survivor";
  const impDetected = OUTCOME_CLASS[cur.improved.outcome] === "detected";
  const where = cur.mutant ? `${cur.mutant.file}, line ${cur.mutant.location.start_line}` : cur.challenge?.diff ? `line ${cur.challenge.diff.first_line}` : "";
  return (
    <section className="trace" aria-label="Trace from requirement to detecting test">
      <div className="trace-head">
        <h3>From requirement to detecting test</h3>
        <span className="tag measured">{source}</span>
      </div>
      <ol className="trace-steps">
        <li>
          <p className="step-label"><span className="n" aria-hidden="true">1</span>Requirement {cur.requirement}</p>
          <p>{req ? req.text : "The requirement text is not shown because the fixture context is unavailable."}</p>
          <p className="muted small">Association comes from the manifest. It does not show the tests are specific to this requirement.</p>
        </li>
        <li>
          <p className="step-label"><span className="n" aria-hidden="true">2</span>Code change</p>
          {d ? <p className="mono diffline"><Mark t={d.orig} a={d.oStart} b={d.oEnd} cls="was" /> <span aria-hidden="true">→</span><span className="sr-only"> becomes </span> <Mark t={d.mut} a={d.mStart} b={d.mEnd} cls="now" /></p> : null}
          <p className="muted small">{cur.mutant ? `${cur.mutant.family.replace(/_/g, " ")} in ${where}` : "Predeclared controlled challenge"}</p>
        </li>
        <li>
          <p className="step-label"><span className="n" aria-hidden="true">3</span>Measured outcomes</p>
          <p className="chips"><Chip label="Weak" outcome={cur.weak.outcome} /><Chip label="Improved" outcome={cur.improved.outcome} /></p>
          <p className="muted small">{CLASS_LABEL[OUTCOME_CLASS[cur.weak.outcome]]} (weak); {CLASS_LABEL[OUTCOME_CLASS[cur.improved.outcome]]} (improved).</p>
        </li>
        <li>
          <p className="step-label"><span className="n" aria-hidden="true">4</span>Tests that detected it</p>
          {imf.length > 0 || wf.length > 0 ? (
            <ul className="tests">
              {wf.map((t) => <li key={`w${t}`}><span className="muted">weak</span> <code><Breakable text={t} /></code></li>)}
              {imf.map((t) => <li key={`i${t}`}><span className="muted">improved</span> <code><Breakable text={t} /></code></li>)}
            </ul>
          ) : <p>No claimed test failed in either suite.</p>}
        </li>
      </ol>
      {cur.kind === "challenge" && <p className="muted small">The predeclared controlled challenge was not a blind experiment.</p>}
      <p className="what"><span className="tag illustrative">Illustrative explanation, not measured</span>
        {weakMissed && impDetected
          ? " With this change in place, every claimed test in the weak suite still passed, so a fault like it could ship while that suite stayed green. The improved suite adds the test or tests listed above, and they fail on the changed code."
          : weakMissed
            ? " With this change in place, every claimed test in the weak suite still passed, so a fault like it could ship while that suite stayed green. The improved suite did not detect it either."
            : impDetected
              ? " The claimed tests fail when this change is made, so a fault like it would be noticed."
              : " This outcome is not a conclusive detection or survival, so no conclusion is drawn about the tests."}
        {" "}This describes the recorded result for one synthetic fixture. It does not say the tests are good or the code is correct.
      </p>
    </section>
  );
}
