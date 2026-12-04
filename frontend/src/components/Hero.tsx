// The product hero above the Workbench. One page, one product: the numbers here are counted from the validated
// Report's strands at render time and the provenance comes from the Report's own Run_Metadata. Nothing is typed in.

import { useState } from "react";
import type { EvidenceView } from "../model/evidence.ts";
import type { Workbench } from "../model/workbench.ts";
import { OUTCOME_CLASS } from "../model/outcomes.ts";
import { Icon } from "./Icon.tsx";

export const REPO_URL = "https://github.com/ankitks1209/ghostproof";

export function scrollToWorkbench() {
  const el = document.getElementById("workbench");
  if (!el) return;
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  el.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" });
  el.focus({ preventScroll: true });
}

const STEPS: [string, string][] = [
  ["Mutate", "Make small, controlled changes to the code: swap a comparison, change a boolean connector or negate a condition."],
  ["Execute", "Run the claimed tests against each changed copy, with the unchanged code as the baseline."],
  ["Reveal", "Record which changes the tests detected and which they did not, as hash-checked evidence you can inspect below."],
];

export function Hero({ ev, wb, how, setHow }: { ev: EvidenceView; wb: Workbench; how: boolean; setHow: (v: boolean) => void }) {
  const n = wb.strands.length;
  const m = ev.report.run_metadata;
  const det = (s: "weak" | "improved") => wb.strands.filter((x) => x[s].outcome === "KILLED").length;
  const w = det("weak"), i = det("improved");
  const gained = wb.strands.filter((x) => x.weak.outcome !== "KILLED" && x.improved.outcome === "KILLED").length;
  const lost = wb.strands.filter((x) => x.weak.outcome === "KILLED" && x.improved.outcome !== "KILLED").length;
  const row = (label: string, suite: "weak" | "improved", k: number, base: number) => (
    <div className={`cmp-row ${suite}`}>
      <span className="who" aria-hidden="true">{label}</span>
      <span className="meter" aria-hidden="true">
        {wb.strands.map((x, idx) => <span key={x.key} className={`seg c-${OUTCOME_CLASS[x[suite].outcome]}`} style={{ ["--i" as string]: idx + base }} />)}
      </span>
      <span className="val" aria-hidden="true"><b>{k}</b><span>/{n}</span></span>
      <span className="sr-only">{label}: {k} of {n} requirement-associated generated mutants detected by the claimed tests.</span>
    </div>
  );
  return (
    <>
      <section className="hero" aria-labelledby="hero-h">
        <div className="hero-copy">
          <p className="eyebrow">Mutation-based test evidence</p>
          <h2 id="hero-h">Your tests pass. <em>Would they catch the bug?</em></h2>
          <p className="lede">GhostProof introduces controlled faults into code and reveals what your passing tests fail to detect.</p>
          <div className="cta">
            <a className="btn primary" href="#workbench" onClick={(e) => { e.preventDefault(); scrollToWorkbench(); }}>Explore the experiment<Icon name="chevron" /></a>
            <button type="button" className="btn" aria-expanded={how} aria-controls="how-it-works" onClick={() => setHow(!how)}>How it works</button>
          </div>
        </div>
        <div className="hero-visual cmp" role="group" aria-label="Same generated mutants, two test suites">
          <p className="cmp-title">Same {n} generated mutants. Two test suites.</p>
          {row("Weak suite", "weak", w, 0)}
          {row("Improved suite", "improved", i, n + 2)}
          <p className="cmp-note">
            Each block is one requirement-associated generated mutant: filled means detected by the claimed tests, dashed outline means not detected.
            {gained > 0 ? ` ${gained} that the weak suite missed ${gained === 1 ? "is" : "are"} detected by the improved suite.` : ""}
            {lost > 0 ? ` ${lost} detected by the weak suite ${lost === 1 ? "is" : "are"} not detected by the improved suite.` : ""}
          </p>
          <div className="prov-block">
            <p className="prov">
            <strong>{m.evidence_source === "recorded" ? "Recorded evidence" : "Live run"}</strong>
            {m.evidence_source === "recorded" ? `, recorded ${m.finished_at}, revision ${m.provenance.evaluated_source_revision.slice(0, 7)}. ` : `, started ${m.started_at}. `}
            Evidence_Hash <code>{ev.report.evidence_hash.slice(0, 12)}…</code> recomputed in this browser when the report loaded (an integrity check, not proof of authenticity).
          </p>
            <p className="scope"><strong>Scope.</strong> This experiment runs on one bundled synthetic fixture, <code>{ev.report.evidence_payload.comparable_inputs.fixture_id}</code>, written for this demonstration. It is not your code, and it does not measure real-world projects.</p>
          </div>
        </div>
      </section>
      {how && (
        <section id="how-it-works" className="how" aria-label="How it works">
          <ol>
            {STEPS.map(([t, d], idx) => <li key={t}><span className="step" aria-hidden="true">{idx + 1}</span><h3>{t}</h3><p>{d}</p></li>)}
          </ol>
        </section>
      )}
    </>
  );
}
