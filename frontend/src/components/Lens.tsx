// Ghost Lens: verified source with the selected mutation. Original and mutated whole-file views need a verified hash;
// otherwise only the recorded diff is shown. Requirement association is not proof of coverage or specificity.

import { useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import { splitLines } from "../model/bytes.ts";
import { assignLanes, changedRange, mutantLineSpans, segmentLine } from "../model/lens.ts";
import type { LineSpan, Segment } from "../model/lens.ts";
import { CLASS_LABEL, CLASS_MARK, OUTCOME_CLASS } from "../model/outcomes.ts";
import type { OutcomeClass } from "../model/outcomes.ts";
import { describeResult } from "../model/workbench.ts";
import type { Strand, Workbench } from "../model/workbench.ts";
import { nextGhostKey, stepKey } from "../model/selection.ts";
import type { Selection, SelectionAction } from "../model/selection.ts";
import type { EvidenceView } from "../model/evidence.ts";
import { reconstructMutatedFile } from "../report/snapshot.ts";
import type { Diff } from "../report/types.ts";
import { strandLabel } from "./Dna.tsx";

const cls = (s: Strand, suite: "weak" | "improved"): OutcomeClass => OUTCOME_CLASS[s[suite].outcome];

/** The complete mutated text of a strand (mutant or challenge), only when its recorded SHA-256 verifies. */
export async function verifiedMutatedText(ev: EvidenceView, s: Strand): Promise<{ file: string; text: string } | null> {
  if (ev.context.status !== "verified") return null;
  const snap = { fixture_id: "", evaluated_source_revision: "", files: ev.context.files };
  if (s.mutant) {
    const text = await reconstructMutatedFile(snap, s.mutant);
    return text === null ? null : { file: s.mutant.file, text };
  }
  const c = s.challenge;
  if (!c || !c.diff || !c.source_sha256) return null;
  for (const f of ev.context.list.filter((x) => x.role === "production")) {
    const text = await reconstructMutatedFile(snap, { file: f.path, diff: c.diff, mutant_source_sha256: c.source_sha256 } as never);
    if (text !== null) return { file: f.path, text };
  }
  return null;
}

export function Lens({ ev, wb, sel, dispatch, strands }: { ev: EvidenceView; wb: Workbench; sel: Selection; dispatch: (a: SelectionAction) => void; strands: Strand[] }) {
  const cur = [...wb.strands, ...wb.challenges].find((s) => s.key === sel.strandKey) ?? null;
  const [mutated, setMutated] = useState<{ file: string; text: string } | null>(null);
  const [checked, setChecked] = useState(false);
  useEffect(() => {
    let live = true;
    setChecked(false);
    setMutated(null);
    if (cur) void verifiedMutatedText(ev, cur).then((m) => { if (live) { setMutated(m); setChecked(true); } });
    return () => { live = false; };
  }, [ev, cur?.key]);

  const ctx = ev.context;
  const file = sel.file ?? cur?.mutant?.file ?? (ctx.status === "verified" ? ctx.list.find((f) => f.role === "production")?.path ?? null : null);
  const canMutate = mutated !== null;
  const showMutated = sel.view === "mutated" && canMutate && mutated!.file === file;
  const originalText = ctx.status === "verified" && file ? ctx.files[file] : null;
  const text = showMutated ? mutated!.text : originalText;
  const lines = useMemo(() => (text === null || text === undefined ? [] : splitLines(text)), [text]);
  const origLines = useMemo(() => (originalText ? splitLines(originalText) : []), [originalText]);

  // spans for every mutant that lives in this file (visible requirement filter)
  const { spans, overflow } = useMemo(() => {
    if (!sel.lens || showMutated || !file) return { spans: [] as LineSpan[], overflow: new Map<number, number>() };
    const all: LineSpan[] = [];
    for (const s of strands) if (s.mutant && s.mutant.file === file) all.push(...mutantLineSpans(s.key, s.mutant, origLines));
    return assignLanes(all);
  }, [strands, file, origLines, sel.lens, showMutated]);
  const byKey = useMemo(() => new Map([...wb.strands, ...wb.challenges].map((s) => [s.key, s])), [wb]);

  // keep the selected change in view (instant: no motion)
  useEffect(() => {
    document.querySelector<HTMLElement>(".code .ln.selected")?.scrollIntoView({ block: "center", inline: "nearest" });
  }, [cur?.key, text, showMutated]);

  const diff: Diff | null = cur?.mutant?.diff ?? cur?.challenge?.diff ?? null;
  const diffLines = new Set<number>(diff && cur ? Array.from({ length: Math.max(diff.original_lines.length, diff.mutated_lines.length) }, (_, i) => diff.first_line + i) : []);
  const changed = showMutated && diff ? diff.original_lines.map((o, i) => ({ line: diff.first_line + i, r: changedRange(o, diff.mutated_lines[i] ?? "") })) : [];

  const underline = (key: string): string => {
    const s = byKey.get(key);
    if (!s) return "";
    return sel.suite === "both" ? "both" : cls(s, sel.suite);
  };
  const laneClass = (key: string): string => `lane lane-${underline(key)}`;
  const mark = (s: Strand): string => sel.suite === "both"
    ? `W${CLASS_MARK[cls(s, "weak")]} I${CLASS_MARK[cls(s, "improved")]}`
    : `${CLASS_MARK[cls(s, sel.suite)]}`;
  const markLabel = (s: Strand): string => sel.suite === "both"
    ? `weak ${s.weak.outcome}, improved ${s.improved.outcome}` : `${sel.suite} ${s[sel.suite].outcome}`;

  const renderSeg = (seg: Segment, i: number) => {
    let node: ReactNode = seg.text;
    const sorted = [...seg.spans].sort((a, b) => a.lane - b.lane);
    for (const sp of sorted) {
      if (sp.lane === 0) node = <span className={`u-${underline(sp.key)}`} key={`${i}-${sp.lane}`}>{node}</span>;
      else node = <span className={laneClass(sp.key)} key={`${i}-${sp.lane}`} style={{ paddingBottom: sp.lane * 4 }}>{node}</span>;
    }
    return <span key={i}>{node}</span>;
  };

  const step = (dir: 1 | -1) => dispatch({ type: "select", key: stepKey(strands, sel.strandKey, dir), file: undefined });
  const ghost = () => dispatch({ type: "select", key: nextGhostKey(strands, sel.strandKey, sel.suite) });

  return (
    <div>
      <h2 id="lens-h">Ghost Lens{file ? `: ${file}` : ""}</h2>
      <div className="lens-toolbar" role="toolbar" aria-label="Lens controls">
        <button type="button" onClick={() => step(-1)}>Previous mutant</button>
        <button type="button" onClick={() => step(1)}>Next mutant</button>
        <button type="button" onClick={ghost} disabled={nextGhostKey(strands, sel.strandKey, sel.suite) === null}>Next ghost</button>
        <button type="button" aria-pressed={sel.lens} onClick={() => dispatch({ type: "lens" })}>Lens {sel.lens ? "on" : "off"}</button>
        <fieldset className="seg"><legend>Source version</legend>
          {(["original", "mutated"] as const).map((v) => (
            <label key={v}><input type="radio" name="view" value={v} checked={sel.view === v} disabled={v === "mutated" && !canMutate}
              onChange={() => dispatch({ type: "view", view: v })} />{v === "original" ? "Original" : "Mutated"}</label>
          ))}
        </fieldset>
      </div>
      {cur && <p className="muted" id="lens-status">Selected: {strandLabel(cur)}. Weak {describeResult(cur.weak)}; improved {describeResult(cur.improved)}.</p>}
      {sel.view === "mutated" && !canMutate && (
        <p className="notice" role="note">
          The whole mutated file is not shown. {ctx.status !== "verified" ? "Fixture context is unavailable." : !checked ? "Checking the recorded digest." : "Rebuilding it from the recorded diff did not reproduce the recorded mutant_source_sha256."}{" "}
          Only the recorded diff is shown below.
        </p>
      )}
      {ctx.status === "verified" && file && text != null ? (
        <div className="code" role="region" aria-labelledby="lens-h" tabIndex={0} aria-label={`Source of ${file}, ${showMutated ? "mutated" : "original"}`}>
          {lines.map((l, idx) => {
            const n = idx + 1;
            const here = [...byKey.values()].filter((s) => s.mutant && s.mutant.file === file && s.requirement && (sel.requirement === "all" || s.requirement === sel.requirement) && !showMutated && n >= s.mutant.location.start_line && n <= s.mutant.location.end_line);
            const selectedLine = cur !== null && diffLines.has(n) && (cur.mutant?.file === file || cur.challenge !== undefined);
            const ch = changed.find((c) => c.line === n);
            const segs: Segment[] = showMutated
              ? ch ? [{ text: l.slice(0, ch.r.start), spans: [] }, { text: l.slice(ch.r.start, ch.r.endMutated), spans: [] }, { text: l.slice(ch.r.endMutated), spans: [] }] : [{ text: l, spans: [] }]
              : segmentLine(l, n, spans);
            return (
              <div key={n} className={`ln${selectedLine ? " selected" : ""}`} data-line={n}>
                <span className="num">{n}</span>
                <span className="mark">
                  {here.map((s) => (
                    <button key={s.key} type="button" aria-label={`${strandLabel(s)}: ${markLabel(s)}`} aria-pressed={sel.strandKey === s.key}
                      className="markbtn"
                      onClick={() => dispatch({ type: "select", key: s.key })}>{mark(s)}</button>
                  ))}
                </span>
                <span className={`txt${showMutated ? " crossfade" : ""}`}>
                  {showMutated && ch ? <>{segs[0].text}<span className="changed">{segs[1].text}</span>{segs[2].text}</> : segs.map(renderSeg)}
                  {overflow.get(n) ? <span className="overflow"> +{overflow.get(n)} more</span> : null}
                </span>
              </div>
            );
          })}
        </div>
      ) : (
        <div className="notice alert" role="note">
          <strong>Source context is unavailable.</strong>{" "}
          {ctx.status === "withheld" ? `Reason: ${ctx.reasons.join("; ")}.` : "No file is selected."}{" "}
          The report is still valid, so every outcome stays available in the DNA strip, the inspector, the Flow and the tables. Only the recorded diff is shown below.
        </div>
      )}
      {cur && diff && (
        <section className="card" aria-label="Counterfactual card">
          <h3>Counterfactual: {cur.kind === "challenge" ? `predeclared controlled challenge ${cur.id}` : `mutant ${cur.id.slice(0, 15)}`}</h3>
          <p className="muted">
            {cur.mutant ? `${cur.mutant.family}: ${cur.mutant.original_norm}  becomes  ${cur.mutant.replacement_norm}` : cur.challenge?.description}.
            {" "}Starting at line {diff.first_line}.
          </p>
          <p>Original lines</p><pre className="orig">{diff.original_lines.join("\n")}</pre>
          <p>Modified lines</p><pre className="mut">{diff.mutated_lines.join("\n")}</pre>
          <p>Outcomes: weak {describeResult(cur.weak)} ({CLASS_LABEL[cls(cur, "weak")]}); improved {describeResult(cur.improved)} ({CLASS_LABEL[cls(cur, "improved")]}).</p>
          {cur.kind === "mutant" && <p className="muted">Requirement association is declared in the manifest. It is not evidence that the tests specifically cover this requirement.</p>}
        </section>
      )}
    </div>
  );
}
