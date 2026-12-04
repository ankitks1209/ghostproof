// Recorded evidence view: validates the bundled Report and Fixture_Snapshot in the browser, then shows tables.
// It needs no Backend (Requirement 18.1). Plain semantic HTML: the visual design is decided at Task 14.

import { useEffect, useState } from "react";
import {
  ComparisonTables, ControlledChallengeTable, DownloadReportButton, EvidenceSourceBadge, IncompleteNotice, Limitations,
  MutantDiffs, MutantTable, ProvenanceTable, RequirementSummaryTable, SnapshotStatus,
} from "./components/EvidenceTables.tsx";
import { loadRecordedEvidence, RECORDED_FILE_NAME } from "./report/recorded.ts";
import type { RecordedEvidence } from "./report/recorded.ts";

type State = { phase: "validating" } | { phase: "ready"; evidence: RecordedEvidence };

export function RecordedEvidencePage() {
  const [state, setState] = useState<State>({ phase: "validating" });
  useEffect(() => {
    let live = true;
    void loadRecordedEvidence().then((evidence) => { if (live) setState({ phase: "ready", evidence }); });
    return () => { live = false; };
  }, []);

  return (
    <main>
      <h1>GhostProof</h1>
      <p>Would your tests notice? Trust evidence, not green checkmarks.</p>
      <div role="status" aria-live="polite">
        {state.phase === "validating" && "Validating the recorded report: checking Canonical_JSON, schema, evidence hash and accounting."}
        {state.phase === "ready" && state.evidence.report.ok && "Recorded report validated."}
        {state.phase === "ready" && !state.evidence.report.ok && "The recorded report could not be read."}
      </div>
      {state.phase === "ready" && !state.evidence.report.ok && (
        <section role="alert">
          <h2>Read failure</h2>
          <p>{state.evidence.report.error.code} at {state.evidence.report.error.path || "document root"}: {state.evidence.report.error.reason}.</p>
          <p>No partial results are shown.</p>
        </section>
      )}
      {state.phase === "ready" && state.evidence.report.ok && (() => {
        const { report, bytes } = state.evidence.report;
        const snap = state.evidence.snapshot;
        return (
          <>
            <EvidenceSourceBadge report={report} />
            <DownloadReportButton bytes={bytes} filename={RECORDED_FILE_NAME} />
            <SnapshotStatus snapshot={snap} />
            <h2>Results by requirement</h2>
            <IncompleteNotice report={report} />
            <RequirementSummaryTable report={report} />
            <h2>Mutants</h2>
            <MutantTable report={report} />
            <h2>Weak versus improved</h2>
            <ComparisonTables report={report} />
            <h2>Predeclared controlled challenge</h2>
            <ControlledChallengeTable report={report} />
            <MutantDiffs report={report} snapshot={snap && snap.verified ? snap.snapshot : null} />
            <h2>Provenance</h2>
            <ProvenanceTable report={report} />
            <Limitations report={report} />
          </>
        );
      })()}
    </main>
  );
}
