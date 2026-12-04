import type { FixtureSummary } from "../api/client.ts";
import type { BackendState } from "../api/availability.ts";
import type { EvidenceView } from "../model/evidence.ts";
import type { Selection, SelectionAction } from "../model/selection.ts";
import type { Workbench } from "../model/workbench.ts";
import { DownloadReportButton } from "./EvidenceTables.tsx";
import { Icon } from "./Icon.tsx";
import { REPO_URL, scrollToWorkbench } from "./Hero.tsx";

export function Wordmark() {
  const hollow = <svg viewBox="0 0 10 10" aria-hidden="true" focusable="false"><circle cx="5" cy="5" r="3.6" fill="none" stroke="currentColor" strokeWidth="1.4" /></svg>;
  const filled = <svg viewBox="0 0 10 10" aria-hidden="true" focusable="false"><circle cx="5" cy="5" r="4" fill="currentColor" /></svg>;
  return (
    <h1 className="wordmark" aria-label="GhostProof" title="GhostProof">
      <span aria-hidden="true">gh{hollow}stpr{filled}{filled}f</span>
    </h1>
  );
}

export interface TopBarProps {
  ev: EvidenceView;
  choices: EvidenceView[];
  onChoose: (id: string) => void;
  wb: Workbench;
  sel: Selection;
  dispatch: (a: SelectionAction) => void;
  fixtures: FixtureSummary[];
  backend: { state: BackendState; message: string; retry: () => void; dismiss: () => void; startRun: (id: string) => void };
  onHelp: () => void;
  onLimitations: () => void;
  onHow: () => void;
  onDrawer: (() => void) | null;
  liveReady: boolean;
  onOpenLive: () => void;
}

export function TopBar(p: TopBarProps) {
  const { ev } = p;
  const m = ev.report.run_metadata;
  return (
    <header className="topbar region" id="region-topbar" tabIndex={-1} aria-label="GhostProof">
      <div className="tb-brand">
        <Wordmark />
        <span className="product">Counterfactual Workbench</span>
      </div>
      <nav className="site-nav" aria-label="Primary">
        <a href="#workbench" onClick={(e) => { e.preventDefault(); scrollToWorkbench(); }}>Experiment</a>
        <a href="#how-it-works" onClick={(e) => { e.preventDefault(); p.onHow(); }}>How it works</a>
        <a href="#limitations" onClick={(e) => { e.preventDefault(); p.onLimitations(); }}>Limitations</a>
        <a href={REPO_URL} target="_blank" rel="noopener noreferrer" className="gh"><Icon name="code" />GitHub<span className="sr-only"> (opens the repository in a new tab)</span></a>
      </nav>
      <div className={`badge ${m.evidence_source === "recorded" ? "is-recorded" : "is-live"}`} role="status" aria-label="Evidence source">
        {m.evidence_source === "recorded"
          ? <><strong>Recorded evidence</strong><span className="detail">recorded {m.finished_at}, {m.provenance.environment_label}, revision {m.provenance.evaluated_source_revision.slice(0, 7)}</span></>
          : <><strong>Live run</strong><span className="detail">{m.run_id.slice(0, 8)}, started {m.started_at}</span></>}
      </div>
    </header>
  );
}

export function Toolbar(p: TopBarProps) {
  const { ev, backend } = p;
  const fixtureId = ev.report.evidence_payload.comparable_inputs.fixture_id;
  const run = backend.state.run;
  const live = backend.state.availability.kind === "live";
  const busyRun = run.kind === "starting-run" || run.kind === "running";
  const backendText = backend.state.availability.kind === "live" ? `live (${backend.state.availability.version})` : backend.state.availability.kind === "starting" ? "starting" : "unavailable";
  return (
    <section className="toolbar" aria-label="Workbench controls">
      <div className="tb-controls">
        {p.onDrawer && <button type="button" className="files" onClick={p.onDrawer}><Icon name="folder" />Files</button>}
        <label className="field">Fixture
          <select value={fixtureId} onChange={() => undefined} aria-label="Fixture">
            {(p.fixtures.length ? p.fixtures.map((f) => f.fixture_id) : [fixtureId]).map((id) => <option key={id} value={id}>{id}{id === fixtureId ? " (shown)" : ""}</option>)}
          </select>
        </label>
        {p.choices.length > 1 && (
          <label className="field">Report
            <select value={ev.id} onChange={(e) => p.onChoose(e.target.value)}>
              {p.choices.map((c) => <option key={c.id} value={c.id}>{c.origin === "recorded" ? "Recorded evidence" : `Live run ${c.report.run_metadata.run_id.slice(0, 8)}`}</option>)}
            </select>
          </label>
        )}
      </div>
      <div className="status-line" role="group" aria-label="Backend">
        <span className="muted">Backend: {backendText}{backend.state.availability.kind === "unavailable" ? ". Recorded evidence stays available." : ""}</span>
        {backend.state.availability.kind === "unavailable" && <button type="button" onClick={backend.retry}>Retry</button>}
        {live && !busyRun && <button type="button" onClick={() => backend.startRun(fixtureId)}>Run live verification</button>}
        {run.kind === "busy" && <><span>Another verification is running.</span> <button type="button" onClick={() => backend.startRun(fixtureId)}>Try again</button></>}
        {run.kind === "running" && <span>{run.planned > 0 ? `${run.finished} of ${run.planned} executions finished` : "accepted, waiting for status"}</span>}
        {run.kind === "failed" && <><span>Run failed: {run.reason}</span> <button type="button" onClick={backend.dismiss}>Dismiss</button></>}
        {run.kind === "http-error" && <><span>HTTP {run.status}: {run.message}</span> <button type="button" onClick={backend.dismiss}>Dismiss</button></>}
        {p.liveReady && ev.origin !== "live" && <button type="button" onClick={p.onOpenLive}>Open in workspace</button>}
      </div>
      <div className="tb-actions">
        <DownloadReportButton bytes={ev.bytes} filename={ev.filename} />
        <button type="button" onClick={p.onHelp} aria-haspopup="dialog"><Icon name="key" />Shortcuts</button>
      </div>
    </section>
  );
}
