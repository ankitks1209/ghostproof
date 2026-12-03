// Gate A probe client. Throwaway: not part of the product Frontend.
// No imports on purpose, so it can also be run directly under Node for evidence.

export type ProbeName = "health" | "info" | "pass" | "fail" | "timeout";

export interface ProbeSpec {
  name: ProbeName;
  method: "GET" | "POST";
  path: string;
}

export const PROBES: readonly ProbeSpec[] = [
  { name: "health", method: "GET", path: "/health" },
  { name: "info", method: "GET", path: "/probe/info" },
  { name: "pass", method: "POST", path: "/probe/pass" },
  { name: "fail", method: "POST", path: "/probe/fail" },
  { name: "timeout", method: "POST", path: "/probe/timeout" },
];

export type ProbeResult =
  | { kind: "http"; httpStatus: number; busy: boolean; body: unknown; rawText: string; elapsedMs: number }
  | { kind: "network_error"; message: string; elapsedMs: number }
  | { kind: "not_configured" };

export function joinUrl(base: string, path: string): string {
  return base.replace(/\/+$/, "") + path;
}

export async function runProbe(
  baseUrl: string | undefined,
  spec: ProbeSpec,
  fetchImpl: typeof fetch = fetch,
): Promise<ProbeResult> {
  if (!baseUrl || baseUrl.trim() === "") return { kind: "not_configured" };
  const started = Date.now();
  let response: Response;
  try {
    // No body, no custom headers: no input selects code or parameters.
    response = await fetchImpl(joinUrl(baseUrl.trim(), spec.path), { method: spec.method });
  } catch (err) {
    return {
      kind: "network_error",
      message: err instanceof Error ? `${err.name}: ${err.message}` : String(err),
      elapsedMs: Date.now() - started,
    };
  }
  let rawText = "";
  let body: unknown = null;
  try {
    rawText = await response.text();
    body = rawText === "" ? null : JSON.parse(rawText);
  } catch {
    body = null;
  }
  const detail = (body as { detail?: { error?: unknown } } | null)?.detail;
  const busy = response.status === 409 && detail?.error === "busy";
  return { kind: "http", httpStatus: response.status, busy, body, rawText, elapsedMs: Date.now() - started };
}

function line(label: string, value: unknown): string {
  return `${label}: ${value === undefined || value === null ? "(not reported)" : String(value)}`;
}

/** Plain-text rendering of one probe result. Same text is shown in the page and in the capture. */
export function formatResult(spec: ProbeSpec, r: ProbeResult): string {
  const head = `${spec.method} ${spec.path}`;
  if (r.kind === "not_configured") {
    return `${head}\nNOT CONFIGURED: VITE_API_BASE_URL was not set when this page was built.`;
  }
  if (r.kind === "network_error") {
    return [
      head,
      "RESULT: backend unreachable, network error, or CORS failure",
      `Error: ${r.message}`,
      "A browser reports a blocked cross-origin request and a down server the same way. Check that the backend is running, the URL is correct, and the page origin is in GHOSTPROOF_ALLOWED_ORIGINS.",
      `Elapsed until failure (client-measured): ${r.elapsedMs} ms`,
    ].join("\n");
  }
  const out: string[] = [head, line("HTTP status", r.httpStatus)];
  if (r.busy) {
    out.push("RESULT: busy (409). Another probe is running; nothing was queued. Try again.");
  }
  const b = r.body as Record<string, unknown> | null;
  if (b === null || typeof b !== "object") {
    out.push("Response body was empty or not JSON:", r.rawText.slice(0, 500));
  } else if (spec.name === "health") {
    out.push(line("status", b.status), line("busy", b.busy));
  } else if (spec.name === "info") {
    out.push(
      line("Python version", b.python_version),
      line("Platform", b.platform),
      line("CORS allowed origins (server)", JSON.stringify(b.cors_allowed_origins)),
      line("Probes", JSON.stringify(b.probes)),
    );
    pushMemory(out, b.memory);
  } else if ("outcome" in b) {
    out.push(
      line("Outcome", b.outcome),
      line("Expected outcome", b.expected_outcome),
      line("As expected", b.as_expected),
      line("Exit code", b.exit_code),
      line("Timed out", b.timed_out),
      line("Termination", b.termination),
      line("Elapsed (server-measured, s)", b.elapsed_s),
      line("Temp dir removed", b.temp_dir_removed),
      line("Child reaped", b.child_reaped),
      line("Process group gone", b.process_group_gone),
      line("Python version", b.python_version),
    );
    pushMemory(out, b.memory);
  } else {
    out.push("Unrecognized body:", JSON.stringify(b).slice(0, 500));
  }
  out.push(`Round trip (client-measured): ${r.elapsedMs} ms`);
  return out.join("\n");
}

function pushMemory(out: string[], mem: unknown): void {
  if (mem === null || typeof mem !== "object") return;
  const m = mem as Record<string, unknown>;
  out.push(
    line("Server process RSS now (bytes)", m.own_process_rss_bytes),
    line("Server process RSS source", m.own_process_rss_source),
    line("Server process peak RSS, lifetime (bytes)", m.own_process_peak_rss_bytes),
    line("Child max RSS, cumulative since server start (bytes; not per-call, not an aggregate)", m.child_maxrss_cumulative_bytes),
    line("Aggregate peak memory measured", m.aggregate_peak_memory_measured),
  );
}
