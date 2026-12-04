// The selected counterfactual: the recorded original and modified lines with the changed operator marked.
// Everything shown comes from the validated Report (diff, normalised operators, exact outcomes).

import { changedRange } from "../model/lens.ts";
import { OUTCOME_CLASS } from "../model/outcomes.ts";
import type { Strand } from "../model/workbench.ts";
import { Glyph } from "./Glyph.tsx";

export function diffParts(s: Strand) {
  const diff = s.mutant?.diff ?? s.challenge?.diff ?? null;
  if (!diff) return null;
  const lead = (l: string) => /^[ \t]*/.exec(l)![0].length;
  const all = [...diff.original_lines, ...diff.mutated_lines].filter((l) => l.trim());
  const dedent = all.length ? Math.min(...all.map(lead)) : 0;
  const cut = (ls: string[]) => ls.map((l) => l.slice(dedent)).join("\n");
  const orig = cut(diff.original_lines), mut = cut(diff.mutated_lines);
  const r = changedRange(orig, mut);
  const mStart = r.endMutated === r.start && r.start > 0 ? r.start - 1 : r.start;
  return { diff, orig, mut, oStart: r.start, oEnd: r.endOriginal, mStart, mEnd: r.endMutated };
}

export const Mark = ({ t, a, b, cls }: { t: string; a: number; b: number; cls: string }) => <>{t.slice(0, a)}<mark className={cls}>{t.slice(a, b)}</mark>{t.slice(b)}</>;

export function Chip({ label, outcome }: { label: string; outcome: Strand["weak"]["outcome"] }) {
  return <span className="chip"><span className="who">{label}</span><Glyph cls={OUTCOME_CLASS[outcome]} /><span className="mono code-name">{outcome}</span></span>;
}

/** Compact counterfactual for the first viewport. */
export function CounterfactualPanel({ cur }: { cur: Strand | null }) {
  if (!cur) return <section className="cfp" aria-label="Selected counterfactual"><p className="eyebrow">Selected counterfactual</p><p className="muted">Select a mutant in Mutation DNA.</p></section>;
  const d = diffParts(cur);
  return (
    <section className="cfp" aria-label="Selected counterfactual">
      <p className="eyebrow">Selected counterfactual</p>
      <p className="cfp-id"><span className="mono">{cur.kind === "challenge" ? cur.id : cur.id.slice(0, 15)}</span><span className="muted"> · {cur.requirement}{cur.mutant ? ` · ${cur.mutant.family.replace(/_/g, " ")}` : " · predeclared controlled challenge"}</span></p>
      {d && (
        <div className="cfp-lines" aria-label="Original and modified line">
          <p className="mono"><span className="sign" aria-hidden="true">-</span><span className="sr-only">Original: </span><Mark t={d.orig} a={d.oStart} b={d.oEnd} cls="was" /></p>
          <p className="mono"><span className="sign" aria-hidden="true">+</span><span className="sr-only">Modified: </span><Mark t={d.mut} a={d.mStart} b={d.mEnd} cls="now" /></p>
        </div>
      )}
      {cur.kind === "challenge" && <p className="muted small">The predeclared controlled challenge was not a blind experiment.</p>}
      <p className="cfp-out"><Chip label="Weak suite" outcome={cur.weak.outcome} /><Chip label="Improved suite" outcome={cur.improved.outcome} /></p>
    </section>
  );
}
