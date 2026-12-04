// Availability and run state machine (design diagram, Requirements 18.5 to 18.11). A pure reducer; effects live in
// the hook. No state here simulates progress: counts come from the Backend's status responses only.

export const HEALTH_WAIT_MS = 90_000; // provisional, pending Gate B
export const POLL_MS = 2_000;         // within the approved 1 to 5 second range

export type Availability =
  | { kind: "starting"; since: number }
  | { kind: "live"; version: string; revision: string }
  | { kind: "unavailable" };

export type RunState =
  | { kind: "idle" }
  | { kind: "starting-run" }
  | { kind: "busy"; activeRunId?: string }
  | { kind: "running"; runId: string; finished: number; planned: number }
  | { kind: "completed"; runId: string }
  | { kind: "failed"; runId: string; reason: string; errorCode?: string; hasReport: boolean }
  | { kind: "http-error"; status: number; message: string };

export interface BackendState { availability: Availability; run: RunState }

export type BackendEvent =
  | { type: "health-ok"; version: string; revision: string }
  | { type: "health-timeout" }
  | { type: "retry"; now: number }
  | { type: "run-requested" }
  | { type: "run-accepted"; runId: string }
  | { type: "run-busy"; activeRunId?: string }
  | { type: "status"; runId: string; status: "running" | "completed" | "failed"; finished: number; planned: number; reason?: string; errorCode?: string }
  | { type: "http-error"; status: number; message: string }
  | { type: "dismiss" };

export const initialBackend = (now: number): BackendState => ({ availability: { kind: "starting", since: now }, run: { kind: "idle" } });

export function reduceBackend(s: BackendState, e: BackendEvent): BackendState {
  switch (e.type) {
    case "health-ok": return { ...s, availability: { kind: "live", version: e.version, revision: e.revision } };
    case "health-timeout": return s.availability.kind === "starting" ? { ...s, availability: { kind: "unavailable" } } : s;
    case "retry": return { availability: { kind: "starting", since: e.now }, run: { kind: "idle" } };
    case "run-requested": return { ...s, run: { kind: "starting-run" } };
    case "run-accepted": return { ...s, run: { kind: "running", runId: e.runId, finished: 0, planned: 0 } };
    case "run-busy": return { ...s, run: { kind: "busy", activeRunId: e.activeRunId } };
    case "status":
      if (s.run.kind !== "running" || s.run.runId !== e.runId) return s;
      if (e.status === "running") return { ...s, run: { kind: "running", runId: e.runId, finished: e.finished, planned: e.planned } };
      if (e.status === "completed") return { ...s, run: { kind: "completed", runId: e.runId } };
      return { ...s, run: { kind: "failed", runId: e.runId, reason: e.reason ?? "the run failed", errorCode: e.errorCode, hasReport: e.errorCode === undefined || e.errorCode === "run_deadline_exceeded" || e.errorCode === "termination_failed" || e.errorCode === "run_failed" } };
    case "http-error": return { ...s, run: { kind: "http-error", status: e.status, message: e.message } };
    case "dismiss": return { ...s, run: { kind: "idle" } };
  }
}

/** One announcement string per state, for the live region. */
export function describeBackend(s: BackendState): string {
  const a = s.availability;
  const avail = a.kind === "starting" ? "Backend starting. Recorded evidence stays available." : a.kind === "unavailable" ? "Backend unavailable. Recorded evidence stays available." : `Backend live, version ${a.version}.`;
  const r = s.run;
  switch (r.kind) {
    case "idle": return avail;
    case "starting-run": return "Starting a verification run.";
    case "busy": return "Another verification is running. Try again later.";
    case "running": return r.planned > 0 ? `Running: ${r.finished} of ${r.planned} executions finished.` : "Run accepted. Waiting for the first status.";
    case "completed": return "Run completed. A report is ready to open.";
    case "failed": return `Run failed: ${r.reason}.`;
    case "http-error": return `Request failed with HTTP ${r.status}: ${r.message}`;
  }
}
