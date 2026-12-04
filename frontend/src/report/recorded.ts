// The bundled Recorded_Report and Fixture_Snapshot. Both are imported as raw text so the exact bytes are kept
// (the files are UTF-8 without BOM). No Backend request is involved (Requirement 18.1).

import reportRaw from "../recorded/payment_retry.json?raw";
import snapshotRaw from "../recorded/payment_retry.snapshot.json?raw";
import { utf8 } from "./sha256.ts";
import { loadReport } from "./validate.ts";
import type { LoadResult } from "./validate.ts";
import { verifySnapshot } from "./snapshot.ts";
import type { SnapshotResult } from "./snapshot.ts";
import { ReportError } from "./types.ts";

export const RECORDED_FILE_NAME = "payment_retry.json";

export interface RecordedEvidence {
  report: LoadResult;
  snapshot: SnapshotResult | null;
}

/** Validate the bundled evidence. A recorded view needs Evidence_Source `recorded` (18.4). */
export async function loadRecordedEvidence(): Promise<RecordedEvidence> {
  const bytes = utf8(reportRaw);
  const report = await loadReport(bytes);
  if (report.ok && report.report.run_metadata.evidence_source !== "recorded") {
    return { report: { ok: false, error: new ReportError("/run_metadata/evidence_source", "a recorded view needs Evidence_Source recorded", "wrong_evidence_source") }, snapshot: null };
  }
  if (!report.ok) return { report, snapshot: null };
  return { report, snapshot: await verifySnapshot(utf8(snapshotRaw), report.report) };
}

export const recordedReportBytes = (): Uint8Array => utf8(reportRaw);
