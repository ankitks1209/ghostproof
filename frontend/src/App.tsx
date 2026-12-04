import { useEffect, useMemo, useState } from "react";
import { ProbePage } from "./ProbePage";
import { Workbench } from "./components/Workbench.tsx";
import { useLayoutMode } from "./hooks.ts";
import { contextFromSnapshot } from "./model/context.ts";
import type { EvidenceView } from "./model/evidence.ts";
import { loadRecordedEvidence, RECORDED_FILE_NAME } from "./report/recorded.ts";
import type { RecordedEvidence } from "./report/recorded.ts";
import { useBackend } from "./useBackend.ts";
import "./styles/fonts.css";
import "./styles/tokens.css";
import "./styles/workbench.css";

// Recorded evidence works with no Backend. The Gate A probe page stays reachable at #probe.
export function App() {
  const [hash, setHash] = useState(window.location.hash);
  useEffect(() => {
    const on = () => setHash(window.location.hash);
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  return hash === "#probe" ? <ProbePage /> : <WorkbenchApp />;
}

function WorkbenchApp() {
  const mode = useLayoutMode();
  const backend = useBackend();
  const [recorded, setRecorded] = useState<RecordedEvidence | null>(null);
  const [activeId, setActiveId] = useState("recorded");
  useEffect(() => { void loadRecordedEvidence().then(setRecorded); }, []);

  const recordedView: EvidenceView | null = useMemo(() => {
    if (!recorded || !recorded.report.ok) return null;
    const context = recorded.snapshot && recorded.snapshot.verified
      ? contextFromSnapshot(recorded.snapshot.snapshot)
      : { status: "withheld" as const, reasons: recorded.snapshot && !recorded.snapshot.verified ? recorded.snapshot.problems : ["no fixture snapshot"] };
    return { origin: "recorded", id: "recorded", filename: RECORDED_FILE_NAME, report: recorded.report.report, bytes: recorded.report.bytes, context };
  }, [recorded]);

  if (!recorded) return <main className="app"><p role="status" style={{ padding: 16 }}>Validating the recorded report: Canonical_JSON, schema, evidence hash and accounting.</p></main>;
  if (!recordedView) {
    const e = recorded.report.ok ? null : recorded.report.error;
    return (
      <main className="app"><section role="alert" style={{ padding: 16 }}>
        <h1>GhostProof</h1><h2>The recorded report could not be read</h2>
        <p>{e ? `${e.code} at ${e.path || "document root"}: ${e.reason}.` : "unknown error"}</p><p>No partial results are shown.</p>
      </section></main>
    );
  }
  const choices = backend.live ? [recordedView, backend.live.view] : [recordedView];
  const active = choices.find((c) => c.id === activeId) ?? recordedView;
  return (
    <>
      {backend.readError && <p role="alert" className="notice alert" style={{ margin: 8 }}>{backend.readError}</p>}
      <Workbench key={active.id} ev={active} mode={mode}
        top={{ choices, onChoose: setActiveId, fixtures: backend.fixtures, backend, liveReady: !!backend.live, onOpenLive: () => backend.live && setActiveId(backend.live.view.id) }} />
    </>
  );
}
