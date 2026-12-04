// The Counterfactual Workbench for ONE validated report. Remounted (key) whenever the report changes, so selection
// always resets and two independent reports are never paired.

import { useCallback, useEffect, useMemo, useReducer, useRef, useState } from "react";
import type { ReactNode } from "react";
import type { LayoutMode } from "../hooks.ts";
import type { EvidenceView } from "../model/evidence.ts";
import { initialSelection, nextGhostKey, reduceSelection, stepKey } from "../model/selection.ts";
import { shortcutFor } from "../model/shortcuts.ts";
import type { ShortcutAction } from "../model/shortcuts.ts";
import { buildWorkbench, strandsFor } from "../model/workbench.ts";
import { describeResult } from "../model/workbench.ts";
import { ComparisonTables, ControlledChallengeTable, RequirementSummaryTable, IncompleteNotice } from "./EvidenceTables.tsx";
import { Dna, strandLabel } from "./Dna.tsx";
import { CounterfactualPanel } from "./Counterfactual.tsx";
import { Hero } from "./Hero.tsx";
import { Icon } from "./Icon.tsx";
import { OUTCOME_CLASS } from "../model/outcomes.ts";
import { Explorer } from "./Explorer.tsx";
import { FlowGraph } from "./FlowGraph.tsx";
import { GlyphDefs } from "./Glyph.tsx";
import { Help } from "./Help.tsx";
import { Lens } from "./Lens.tsx";
import { Realities } from "./Realities.tsx";
import { DiscardTable, LimitationsText, ProvenanceTables, StrandTable, TransitionMatrixTable } from "./Tables.tsx";
import { TopBar, Toolbar } from "./TopBar.tsx";
import type { TopBarProps } from "./TopBar.tsx";

type DockTab = "flow" | "provenance" | "tables" | "limitations";
type MobileTab = "code" | "realities" | "flow" | "more";
type SideTab = "source" | "inspector";

const REGIONS = ["region-topbar", "region-dna", "region-explorer", "region-lens", "region-inspector", "region-dock"];

export function Workbench(props: { ev: EvidenceView; mode: LayoutMode; top: Omit<TopBarProps, "ev" | "wb" | "sel" | "dispatch" | "onHelp" | "onLimitations" | "onDrawer" | "onHow"> }) {
  const { ev, mode } = props;
  const wb = useMemo(() => buildWorkbench(ev.report), [ev]);
  const [sel, dispatch] = useReducer(reduceSelection, undefined, () => initialSelection(wb.strands));
  const [dock, setDock] = useState<DockTab>("flow");
  const [mTab, setMTab] = useState<MobileTab>("code");
  const [sTab, setSTab] = useState<SideTab>("source");
  const [drawer, setDrawer] = useState(false);
  const [help, setHelp] = useState(false);
  const [how, setHow] = useState(false);
  const [singleKeys, setSingleKeys] = useState(true);
  const [announce, setAnnounce] = useState("");
  const rootRef = useRef<HTMLDivElement>(null);

  const visible = strandsFor(wb, sel.requirement);
  const cur = [...wb.strands, ...wb.challenges].find((s) => s.key === sel.strandKey) ?? null;

  useEffect(() => {
    if (cur) setAnnounce(`Selected ${strandLabel(cur)}. Weak ${describeResult(cur.weak)}. Improved ${describeResult(cur.improved)}.`);
  }, [sel.strandKey]);
  useEffect(() => { setAnnounce(`Suite: ${sel.suite}.`); }, [sel.suite]);
  useEffect(() => { setAnnounce(sel.lens ? "Lens on." : "Lens off."); }, [sel.lens]);

  const openLimitations = useCallback(() => {
    setDock("limitations");
    if (mode === "mobile") setMTab("more");
    setTimeout(() => document.getElementById("limitations")?.focus(), 0);
  }, [mode]);

  const cycleRegion = useCallback((dir: 1 | -1) => {
    const els = REGIONS.map((id) => document.getElementById(id)).filter((e): e is HTMLElement => !!e && e.offsetParent !== null);
    if (!els.length) return;
    const i = els.findIndex((e) => e.contains(document.activeElement));
    const next = els[(i + dir + els.length) % els.length];
    next.focus();
    setAnnounce(`Region: ${next.getAttribute("aria-label") ?? next.id}.`);
  }, []);

  const act = useCallback((a: ShortcutAction) => {
    switch (a) {
      case "next": dispatch({ type: "select", key: stepKey(visible, sel.strandKey, 1) }); break;
      case "previous": dispatch({ type: "select", key: stepKey(visible, sel.strandKey, -1) }); break;
      case "next-ghost": { const k = nextGhostKey(visible, sel.strandKey, sel.suite); if (k) dispatch({ type: "select", key: k }); else setAnnounce("No other ghost in this view."); break; }
      case "lens": dispatch({ type: "lens" }); break;
      case "weak": case "both": case "improved": dispatch({ type: "suite", suite: a }); break;
      case "toggle-view": dispatch({ type: "view", view: sel.view === "original" ? "mutated" : "original" }); break;
      case "help": setHelp(true); break;
      case "escape": if (help) setHelp(false); else if (drawer) setDrawer(false); break;
      case "region-next": cycleRegion(1); break;
      case "region-previous": cycleRegion(-1); break;
    }
  }, [visible, sel, help, drawer, cycleRegion]);

  useEffect(() => {
    const on = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement | null;
      const a = shortcutFor({ key: e.key, shiftKey: e.shiftKey, ctrlKey: e.ctrlKey, metaKey: e.metaKey, altKey: e.altKey, targetTag: t?.tagName, editable: !!t?.isContentEditable, singleKeyEnabled: singleKeys });
      if (!a) return;
      if (a === "escape" && !help && !drawer) return;
      if (a !== "region-next" && a !== "region-previous" && a !== "escape" && help) return;
      e.preventDefault();
      act(a);
    };
    window.addEventListener("keydown", on);
    return () => window.removeEventListener("keydown", on);
  }, [act, singleKeys, help, drawer]);

  const explorer = <div className="panel explorer region" id="region-explorer" tabIndex={0} role="region" aria-label="Repository Explorer"><Explorer ev={ev} wb={wb} sel={sel} dispatch={dispatch} /></div>;
  const lens = <div className="panel region" id="region-lens" tabIndex={0} role="region" aria-label="Ghost Lens"><Lens ev={ev} wb={wb} sel={sel} dispatch={dispatch} strands={visible} /></div>;
  const inspector = <div className="panel region" id="region-inspector" tabIndex={0} role="region" aria-label="Parallel Realities inspector"><Realities report={ev.report} wb={wb} sel={sel} /></div>;

  const flowPane = (vertical: boolean) => (
    <div className="flow-pane">
      <div className="flow-main">
        <FlowGraph strands={visible} sel={sel} dispatch={dispatch} vertical={vertical} title="Evidence Flow: same mutant, two suites" />
        {wb.challenges.length > 0 && (
          <div className="flow-cc">
            <h2>Predeclared controlled challenge (not part of the generated totals)</h2>
            <p className="muted small">The predeclared controlled challenge was not a blind experiment.</p>
            <FlowGraph strands={wb.challenges.filter((c) => sel.requirement === "all" || c.requirement === sel.requirement)} sel={sel} dispatch={dispatch} vertical={vertical} title="Predeclared controlled challenge" />
          </div>
        )}
      </div>
      <div className="flow-side"><TransitionMatrixTable strands={visible} /></div>
    </div>
  );
  const tablesPane = (
    <>
      <IncompleteNotice report={ev.report} />
      <RequirementSummaryTable report={ev.report} />
      <StrandTable strands={visible} sel={sel} dispatch={dispatch} caption="Generated mutants: exact outcomes in each suite (equivalent of Mutation DNA and the Lens marks)" />
      <StrandTable strands={wb.challenges} sel={sel} dispatch={dispatch} caption="Predeclared controlled challenge (separate from generated mutants)" />
      <ComparisonTables report={ev.report} />
      <ControlledChallengeTable report={ev.report} />
      <DiscardTable wb={wb} />
    </>
  );
  const provPane = <ProvenanceTables report={ev.report} hashVerified contextNote={ev.context.status === "verified" ? ev.context.note : `Withheld: ${ev.context.reasons.join("; ")}`} />;
  const limitsPane = <LimitationsText report={ev.report} />;

  const dockTabs: [DockTab, string][] = [["flow", "Evidence Flow"], ["provenance", "Provenance"], ["tables", "Tables"], ["limitations", "Limitations"]];
  const dockBody: Record<DockTab, ReactNode> = { flow: flowPane(false), provenance: provPane, tables: tablesPane, limitations: limitsPane };

  const guided = wb.strands.find((x) => OUTCOME_CLASS[x.weak.outcome] === "survivor" && x.improved.outcome === "KILLED") ?? null;
  const startGuided = () => {
    if (!guided) return;
    dispatch({ type: "select", key: guided.key, file: guided.mutant?.file });
    dispatch({ type: "suite", suite: "both" });
    setTimeout(() => document.getElementById("region-lens")?.scrollIntoView({ block: "start", behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" }), 0);
  };
  const topProps = { ...props.top, ev, wb, sel, dispatch, onHelp: () => setHelp(true), onLimitations: openLimitations, onHow: () => { setHow(true); setTimeout(() => document.getElementById("how-it-works")?.scrollIntoView({ block: "nearest" }), 0); }, onDrawer: mode === "wide" ? null : () => setDrawer(true) };

  return (
    <div className="app" ref={rootRef}>
      <GlyphDefs />
      <a className="skip" href="#region-lens">Skip to the source viewer</a>
      <TopBar {...topProps} />
      <Hero ev={ev} wb={wb} how={how} setHow={setHow} />
      <Toolbar {...topProps} />
      <section className="stage" id="workbench" tabIndex={-1} aria-label="Counterfactual Workbench">
        <div className="stage-title">
          <h2 className="question">Would your tests notice?</h2>
          <p className="positioning">Trust evidence, not green checkmarks.</p>
          {guided && <button type="button" className="btn guide" onClick={startGuided}><Icon name="ghost" />Start with a mutant the weak suite missed</button>}
          <p className="guide-hint muted small">Each column below is one generated mutant: top is the weak suite, bottom is the improved suite. Select one to read the change, the measured outcomes and the tests that detected it.</p>
        </div>
        <div className="stage-row">
          <Dna wb={wb} sel={sel} dispatch={dispatch} />
          <CounterfactualPanel cur={cur} />
        </div>
        {ev.origin === "live" && <p className="notice" role="note">This is a live run. It replaced the recorded report only because you opened it. The recorded report is still available in the Report selector.</p>}
      </section>
      {mode === "mobile" ? (
        <main className="workspace mobile" id="main">
          <div className="panel" role="tabpanel" aria-label={mTab}>
            {mTab === "code" && <>{lens}</>}
            {mTab === "realities" && inspector}
            {mTab === "flow" && flowPane(true)}
            {mTab === "more" && (
              <>
                {explorer}
                <h2>Provenance</h2>{provPane}
                <h2>Tables</h2>{tablesPane}
                {limitsPane}
              </>
            )}
          </div>
          <div className="tabs-bottom" role="tablist" aria-label="Workbench sections">
            {([["code", "Code", "code"], ["realities", "Realities", "grid"], ["flow", "Flow", "flow"], ["more", "More", "more"]] as [MobileTab, string, string][]).map(([k, l, ic]) => (
              <button key={k} type="button" role="tab" aria-selected={mTab === k} onClick={() => setMTab(k)}><Icon name={ic} /><span>{l}</span></button>
            ))}
          </div>
        </main>
      ) : (
        <>
          <main className={`workspace ${mode}`} id="main">
            {mode === "wide" && explorer}
            {mode === "tablet" ? (
              <div>
                <div className="tabs" role="tablist" aria-label="Source and inspector">
                  <button type="button" role="tab" aria-selected={sTab === "source"} onClick={() => setSTab("source")}>Source</button>
                  <button type="button" role="tab" aria-selected={sTab === "inspector"} onClick={() => setSTab("inspector")}>Inspector</button>
                </div>
                {sTab === "source" ? lens : inspector}
              </div>
            ) : (<>{lens}{inspector}</>)}
          </main>
          <section className="dock region" id="region-dock" tabIndex={-1} aria-label="Evidence dock">
            <div className="tabs" role="tablist" aria-label="Evidence dock">
              {dockTabs.map(([k, l]) => <button key={k} type="button" role="tab" aria-selected={dock === k} onClick={() => setDock(k)}>{l}</button>)}
            </div>
            <div role="tabpanel">{dockBody[dock]}</div>
          </section>
        </>
      )}
      {drawer && mode !== "wide" && (
        <div className="drawer" role="dialog" aria-label="Repository Explorer drawer" aria-modal="false">
          <button type="button" onClick={() => setDrawer(false)}>Close files</button>
          {explorer}
        </div>
      )}
      <Help open={help} onClose={() => setHelp(false)} singleKeys={singleKeys} setSingleKeys={setSingleKeys} />
      <div className="sr-only" role="status" aria-live="polite">{announce}</div>
      <div className="sr-only" role="status" aria-live="polite">{props.top.backend.message}</div>
    </div>
  );
}
