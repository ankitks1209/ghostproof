// Effects for the Backend state machine: health polling, run start, status polling, report fetch. Uses only the six
// approved operations. Progress comes from the Backend's status responses and is never simulated.

import { useCallback, useEffect, useReducer, useRef, useState } from "react";
import { api, API_BASE, ApiFailure } from "./api/client.ts";
import type { FixtureSummary } from "./api/client.ts";
import { HEALTH_WAIT_MS, POLL_MS, describeBackend, initialBackend, reduceBackend } from "./api/availability.ts";
import { contextFromApi } from "./model/context.ts";
import type { FixtureDetailResponse } from "./model/context.ts";
import type { EvidenceView } from "./model/evidence.ts";
import { loadReport } from "./report/validate.ts";

export interface LiveReady { view: EvidenceView }

export function useBackend() {
  const [state, dispatch] = useReducer(reduceBackend, undefined, () => initialBackend(Date.now()));
  const [fixtures, setFixtures] = useState<FixtureSummary[]>([]);
  const [live, setLive] = useState<LiveReady | null>(null);
  const [readError, setReadError] = useState<string | null>(null);
  const fixtureId = useRef("payment_retry");

  const since = state.availability.kind === "starting" ? state.availability.since : 0;
  useEffect(() => {
    if (state.availability.kind !== "starting") return;
    if (!API_BASE) { dispatch({ type: "health-timeout" }); return; }
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const tick = async () => {
      try {
        const h = await api.health();
        if (!cancelled) dispatch({ type: "health-ok", version: h.version, revision: h.evaluated_source_revision });
      } catch {
        if (cancelled) return;
        if (Date.now() - since >= HEALTH_WAIT_MS) dispatch({ type: "health-timeout" });
        else timer = setTimeout(tick, 5_000);
      }
    };
    void tick();
    return () => { cancelled = true; if (timer) clearTimeout(timer); };
  }, [state.availability.kind, since]);

  useEffect(() => {
    if (state.availability.kind !== "live") return;
    let cancelled = false;
    api.fixtures().then((f) => { if (!cancelled) setFixtures(f); }).catch(() => { /* the selector keeps the bundled fixture */ });
    return () => { cancelled = true; };
  }, [state.availability.kind]);

  const runId = state.run.kind === "running" ? state.run.runId : null;
  useEffect(() => {
    if (!runId) return;
    let cancelled = false;
    const poll = async () => {
      try {
        const st = await api.runStatus(runId);
        if (cancelled) return;
        dispatch({ type: "status", runId, status: st.status, finished: st.finished_executions, planned: st.planned_executions, reason: st.reason, errorCode: st.error_code });
        if (st.status !== "running") await fetchReport(runId, st.status === "completed" || st.error_code === undefined || ["run_deadline_exceeded", "termination_failed", "run_failed"].includes(st.error_code));
      } catch (e) {
        if (cancelled) return;
        const f = e instanceof ApiFailure ? e.info : { status: 0, message: "the Backend could not be reached" };
        dispatch({ type: "http-error", status: f.status, message: f.message });
      }
    };
    const fetchReport = async (id: string, expected: boolean) => {
      if (!expected) return;
      try {
        const bytes = await api.runReport(id);
        const loaded = await loadReport(bytes);
        if (!loaded.ok) { setReadError(`The live report could not be read (${loaded.error.code} at ${loaded.error.path || "document root"}: ${loaded.error.reason}). No partial results are shown.`); return; }
        let detail: FixtureDetailResponse | null = null;
        try { detail = await api.fixtureDetail(fixtureId.current); } catch { /* context stays withheld */ }
        const context = detail ? await contextFromApi(detail, loaded.report) : { status: "withheld" as const, reasons: ["the fixture sources could not be fetched from the Backend"] };
        setLive({ view: { origin: "live", id: `live-${id}`, filename: `ghostproof-report-${id}.json`, report: loaded.report, bytes: loaded.bytes, context } });
        setReadError(null);
      } catch (e) {
        const f = e instanceof ApiFailure ? e.info : { status: 0, message: "the Backend could not be reached" };
        dispatch({ type: "http-error", status: f.status, message: f.message });
      }
    };
    void poll();
    const t = setInterval(poll, POLL_MS);
    return () => { cancelled = true; clearInterval(t); };
  }, [runId]);

  const startRun = useCallback(async (id: string) => {
    fixtureId.current = id;
    setReadError(null);
    dispatch({ type: "run-requested" });
    try {
      const r = await api.startRun(id);
      dispatch({ type: "run-accepted", runId: r.run_id });
    } catch (e) {
      const f = e instanceof ApiFailure ? e.info : { status: 0, code: "network_error", message: "the Backend could not be reached", activeRunId: undefined };
      if (f.status === 409) dispatch({ type: "run-busy", activeRunId: "activeRunId" in f ? f.activeRunId : undefined });
      else dispatch({ type: "http-error", status: f.status, message: f.message });
    }
  }, []);

  return {
    state, fixtures, live, readError, message: describeBackend(state),
    retry: () => dispatch({ type: "retry", now: Date.now() }),
    dismiss: () => dispatch({ type: "dismiss" }),
    startRun,
  };
}
