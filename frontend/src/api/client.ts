// The six approved API operations, and nothing else. The base URL is build-time configuration.

export const API_BASE: string = ((import.meta as unknown as { env?: Record<string, string> }).env?.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

export interface ApiError { status: number; code: string; message: string; activeRunId?: string }

export class ApiFailure extends Error {
  info: ApiError;
  constructor(info: ApiError) {
    super(`${info.status} ${info.code}: ${info.message}`);
    this.info = info;
  }
}

async function request(path: string, init?: RequestInit, fetchImpl: typeof fetch = fetch): Promise<Response> {
  let res: Response;
  try {
    res = await fetchImpl(`${API_BASE}/api/v1${path}`, init);
  } catch {
    throw new ApiFailure({ status: 0, code: "network_error", message: "the Backend could not be reached" });
  }
  if (!res.ok) {
    let body: { error_code?: string; message?: string; active_run_id?: string } = {};
    try { body = await res.json(); } catch { /* non-JSON error body */ }
    throw new ApiFailure({ status: res.status, code: body.error_code ?? "http_error", message: body.message ?? `HTTP ${res.status}`, activeRunId: body.active_run_id });
  }
  return res;
}

export interface Health { version: string; evaluated_source_revision: string }
export interface FixtureSummary { fixture_id: string; title: string; description: string; requirement_ids: string[] }
export interface RunStatusResponse { status: "running" | "completed" | "failed"; finished_executions: number; planned_executions: number; reason?: string; error_code?: string }

export const api = {
  health: async (f?: typeof fetch): Promise<Health> => (await request("/health", undefined, f)).json(),
  fixtures: async (f?: typeof fetch): Promise<FixtureSummary[]> => (await request("/fixtures", undefined, f)).json(),
  fixtureDetail: async (id: string, f?: typeof fetch) => (await request(`/fixtures/${encodeURIComponent(id)}`, undefined, f)).json(),
  startRun: async (fixtureId: string, f?: typeof fetch): Promise<{ run_id: string; status: string }> =>
    (await request("/runs", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ fixture_id: fixtureId }) }, f)).json(),
  runStatus: async (runId: string, f?: typeof fetch): Promise<RunStatusResponse> => (await request(`/runs/${encodeURIComponent(runId)}`, undefined, f)).json(),
  /** The exact Canonical_JSON bytes; they are validated by the report loader and kept unchanged for download. */
  runReport: async (runId: string, f?: typeof fetch): Promise<Uint8Array> => new Uint8Array(await (await request(`/runs/${encodeURIComponent(runId)}/report`, undefined, f)).arrayBuffer()),
};
