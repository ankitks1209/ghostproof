// Ghost Lens: verified source with the selected mutation. Original and mutated whole-file views need a verified hash;
// otherwise only the recorded diff is shown. Requirement association is not proof of coverage or specificity.

import { useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import { splitLines } from "../model/bytes.ts";
import { assignLanes, changedRange, mutantLineSpans, segmentLine } from "../model/lens.ts";
import type { LineSpan, Segment } from "../model/lens.ts";
import { CLASS_LABEL, OUTCOME_CLASS } from "../model/outcomes.ts";
import type { OutcomeClass } from "../model/outcomes.ts";
import { describeResult } from "../model/workbench.ts";
import type { Strand, Workbench } from "../model/workbench.ts";
import { nextGhostKey, stepKey } from "../model/selection.ts";
import type { Selection, SelectionAction } from "../model/selection.ts";
import type { EvidenceView } from "../model/evidence.ts";
import { reconstructMutatedFile } from "../report/snapshot.ts";
import type { Diff } from "../report/types.ts";
import { strandLabel } from "./Dna.tsx";
import { Glyph } from "./Glyph.tsx";
import { Icon } from "./Icon.tsx";
import { Trace } from "./Trace.tsx";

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
  const [full, setFull] = useState(false);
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
  // Only after the user changes the selection, and only when the changed line is off screen (never on first paint).
  const firstPaint = useRef(true);
  useEffect(() => {
    if (firstPaint.current) { firstPaint.current = false; return; }
    document.querySelector<HTMLElement>(".code .ln.selected")?.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [cur?.key, text, showMutated]);

  const marksPerLine = (n: number) => (showMutated ? 0 : [...byKey.values()].filter((s) => s.mutant && s.mutant.file === file && (sel.requirement === "all" || s.requirement === sel.requirement) && n >= s.mutant.location.start_line && n <= s.mutant.location.end_line).length);
  const maxMarks = lines.reduce((m, _l, i) => Math.max(m, marksPerLine(i + 1)), 0);
  const markW = sel.suite === "both" ? 28 : 26;
  // Start on the selected mutation: show the lines around it, with the rest of the file one click away.
  const focus = cur?.mutant && cur.mutant.file === file ? { a: cur.mutant.location.start_line, b: cur.mutant.location.end_line } : null;
  const excerpt = !!focus && !full && lines.length > 18;
  const from = excerpt ? Math.max(1, focus!.a - 6) : 1;
  const to = excerpt ? Math.min(lines.length, focus!.b + 6) : lines.length;
  const diff: Diff | null = cur?.mutant?.diff ?? cur?.challenge?.diff ?? null;
  const diffLines = new Set<number>(diff && cur ? Array.from({ length: Math.max(diff.original_lines.length, diff.mutated_lines.length) }, (_, i) => diff.first_line + i) : []);
  // When the mutation only deleted characters the changed range on the mutated side is empty, so mark the character before the deletion.
  const widen = (r: { start: number; endOriginal: number; endMutated: number }) => ({ ...r, start: r.endMutated === r.start && r.start > 0 ? r.start - 1 : r.start });
  const changed = showMutated && diff ? diff.original_lines.map((o, i) => ({ line: diff.first_line + i, r: widen(changedRange(o, diff.mutated_lines[i] ?? "")) })) : [];

  const underline = (key: string): string => {
    const s = byKey.get(key);
    if (!s) return "";
    return sel.suite === "both" ? "both" : cls(s, sel.suite);
  };
  const laneClass = (key: string): string => `lane lane-${underline(key)}`;
  const mark = (s: Strand) => sel.suite === "both"
    ? <><Glyph cls={cls(s, "weak")} /><Glyph cls={cls(s, "improved")} /></>
    : <Glyph cls={cls(s, sel.suite)} />;
  const markLabel = (s: Strand): string => sel.suite === "both"
    ? `weak ${s.weak.outcome}, improved ${s.improved.outcome}` : `${sel.suite} ${s[sel.suite].outcome}`;

  const renderSeg = (seg: Segment, i: number) => {
    let node: ReactNode = seg.text;
    const sorted = [...seg.spans].sort((a, b) => a.lane - b.lane);
    for (const sp of sorted) {
      const on = sp.key === sel.strandKey ? " is-sel" : "";
      if (sp.lane === 0) node = <span className={`u-${underline(sp.key)}${on}`} key={`${i}-${sp.lane}`}>{node}</span>;
      else node = <span className={`${laneClass(sp.key)}${on}`} key={`${i}-${sp.lane}`} style={{ paddingBottom: sp.lane * 4 }}>{node}</span>;
    }
    return <span key={i}>{node}</span>;
  };

  const step = (dir: 1 | -1) => dispatch({ type: "select", key: stepKey(strands, sel.strandKey, dir), file: undefined });
  const ghost = () => dispatch({ type: "select", key: nextGhostKey(strands, sel.strandKey, sel.suite) });

  const lead = (l: string) => { const m = /^[ \t]*/.exec(l); return m ? m[0].length : 0; };
  
  const dedent = Math.min(...[...(diff?.original_lines ?? []), ...(diff?.mutated_lines ?? [])].filter((l) => l.trim()).map(lead), 1e9);
  const cut = (ls: string[]) => ls.map((l) => l.slice(Number.isFinite(dedent) && dedent < 1e9 ? dedent : 0)).join("\n");
  const orig = cut(diff?.original_lines ?? []);
  const mutd = cut(diff?.mutated_lines ?? []);
  const cfChange = diff && cur && diff.original_lines.length ? changedRange(orig, mutd) : null;
  const hi = (t: string, start: number, end: number, cls: string) => cfChange ? <>{t.slice(0, start)}<mark className={cls}>{t.slice(start, end)}</mark>{t.slice(end)}</> : t;
  const chip = (label: string, r: Strand["weak"]) => (
    <span className="chip"><span className="who">{label}</span><Glyph cls={OUTCOME_CLASS[r.outcome]} /><span className="mono code-name">{r.outcome}</span></span>
  );

  return (
    <div className="lens">
      <div className="panel-head">
        <h2 id="lens-h">Ghost Lens{file ? <>: <span className="mono file-name">{file}</span></> : ""}</h2>
        <div className="lens-toolbar" role="toolbar" aria-label="Lens controls">
          <button type="button" onClick={() => step(-1)}><Icon name="prev" />Previous mutant</button>
          <button type="button" onClick={() => step(1)}>Next mutant<Icon name="next" /></button>
          <button type="button" onClick={ghost} disabled={nextGhostKey(strands, sel.strandKey, sel.suite) === null}><Icon name="ghost" />Next ghost</button>
          <button type="button" aria-pressed={sel.lens} onClick={() => dispatch({ type: "lens" })}><Icon name="lens" />Lens {sel.lens ? "on" : "off"}</button>
          {focus && lines.length > 18 && <button type="button" aria-pressed={full} onClick={() => setFull(!full)}>{full ? "Show excerpt" : "Show full file"}</button>}
          <fieldset className="seg"><legend>Source version</legend>
            {(["original", "mutated"] as const).map((v) => (
              <label key={v}><input type="radio" name="view" value={v} checked={sel.view === v} disabled={v === "mutated" && !canMutate}
                onChange={() => dispatch({ type: "view", view: v })} />{v === "original" ? "Original" : "Mutated"}</label>
            ))}
          </fieldset>
        </div>
      </div>
      {cur && (
        <div className="sel-bar" id="lens-status">
          <p className="sel-line"><span className="muted">Selected: </span>{strandLabel(cur)}.</p>
          <p className="sel-out">{chip("Weak", cur.weak)}{chip("Improved", cur.improved)}<span className="sr-only">Weak {describeResult(cur.weak)}; improved {describeResult(cur.improved)}.</span></p>
        </div>
      )}
      {sel.view === "mutated" && !canMutate && (
        <p className="notice" role="note">
          The whole mutated file is not shown. {ctx.status !== "verified" ? "Fixture context is unavailable." : !checked ? "Checking the recorded digest." : "Rebuilding it from the recorded diff did not reproduce the recorded mutant_source_sha256."}{" "}
          Only the recorded diff is shown below.
        </p>
      )}
      {ctx.status === "verified" && file && text != null ? (
        <div className="code" role="region" aria-labelledby="lens-h" tabIndex={0} aria-label={`Source of ${file}, ${showMutated ? "mutated" : "original"}`}
          style={{ ["--markw" as string]: `${Math.max(maxMarks, 0) * markW + (maxMarks ? 8 : 0)}px` }}>
          {excerpt && from > 1 && <button type="button" className="hidden-lines" onClick={() => setFull(true)} aria-expanded="false"><Icon name="chevron" />{from - 1} earlier {from - 1 === 1 ? "line" : "lines"}, show full file</button>}
          {lines.map((l, idx) => {
            const n = idx + 1;
            if (n < from || n > to) return null;
            const here = [...byKey.values()].filter((s) => s.mutant && s.mutant.file === file && s.requirement && (sel.requirement === "all" || s.requirement === sel.requirement) && !showMutated && n >= s.mutant.location.start_line && n <= s.mutant.location.end_line);
            const selectedLine = cur !== null && diffLines.has(n) && (cur.mutant?.file === file || cur.challenge !== undefined);
            const ch = changed.find((c) => c.line === n);
            const segs: Segment[] = showMutated
              ? ch ? [{ text: l.slice(0, ch.r.start), spans: [] }, { text: l.slice(ch.r.start, ch.r.endMutated), spans: [] }, { text: l.slice(ch.r.endMutated), spans: [] }] : [{ text: l, spans: [] }]
              : segmentLine(l, n, spans);
            const k = lead(l);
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
                <span className={`txt${showMutated ? " crossfade" : ""}`} style={{ ["--k" as string]: k }}>
                  {showMutated && ch ? <>{segs[0].text}<span className="changed">{segs[1].text}</span>{segs[2].text}</> : segs.map(renderSeg)}
                  {overflow.get(n) ? <span className="overflow"> +{overflow.get(n)} more</span> : null}
                </span>
              </div>
            );
          })}
          {excerpt && to < lines.length && <button type="button" className="hidden-lines" onClick={() => setFull(true)} aria-expanded="false"><Icon name="chevron" />{lines.length - to} later {lines.length - to === 1 ? "line" : "lines"}, show full file</button>}
        </div>
      ) : (
        <div className="notice alert" role="note">
          <strong>Source context is unavailable.</strong>{" "}
          {ctx.status === "withheld" ? `Reason: ${ctx.reasons.join("; ")}.` : "No file is selected."}{" "}
          The report is still valid, so every outcome stays available in the DNA strip, the inspector, the Flow and the tables. Only the recorded diff is shown below.
        </div>
      )}
      {cur && diff && (
        <><Trace ev={ev} cur={cur} /><details className="cf" aria-label="Counterfactual card"><summary>Recorded diff lines and exact outcomes</summary>
          <h3>Counterfactual: {cur.kind === "challenge" ? `predeclared controlled challenge ${cur.id}` : `mutant ${cur.id.slice(0, 15)}`}</h3>
          <p className="muted">
            {cur.mutant ? <>{cur.mutant.family}: <code>{cur.mutant.original_norm}</code> becomes <code>{cur.mutant.replacement_norm}</code></> : cur.challenge?.description}.
            {" "}Starting at line {diff.first_line}.
          </p>
          <div className="cf-pair">
            <div><p className="cf-label">Original lines</p><pre className="orig"><span className="sign" aria-hidden="true">-</span>{hi(orig, cfChange?.start ?? 0, cfChange?.endOriginal ?? 0, "was")}</pre></div>
            <div><p className="cf-label">Modified lines</p><pre className="mut"><span className="sign" aria-hidden="true">+</span>{hi(mutd, widen(cfChange ?? { start: 0, endOriginal: 0, endMutated: 0 }).start, cfChange?.endMutated ?? 0, "now")}</pre></div>
          </div>
          <p className="cf-out">Outcomes: weak {describeResult(cur.weak)} ({CLASS_LABEL[cls(cur, "weak")]}); improved {describeResult(cur.improved)} ({CLASS_LABEL[cls(cur, "improved")]}).</p>
          {cur.kind === "mutant" && <p className="muted small">Requirement association is declared in the manifest. It is not evidence that the tests specifically cover this requirement.</p>}
        </details></>
      )}
    </div>
  );
}
