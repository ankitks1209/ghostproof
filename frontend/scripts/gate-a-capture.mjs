// Runs the page's fetch/format helper under Node against a live probe and prints plain text.
// Usage: node scripts/gate-a-capture.mjs <base-url> [origin]
// If origin is given, a custom fetch adds an Origin header (Node's fetch permits it via undici).
import { PROBES, runProbe, formatResult } from "../src/probe/probeClient.ts";

const base = process.argv[2];
const origin = process.argv[3];
const f = origin
  ? (url, init) => fetch(url, { ...init, headers: { Origin: origin } })
  : fetch;

for (const spec of PROBES) {
  const r = await runProbe(base, spec, f);
  console.log(formatResult(spec, r));
  console.log("");
}
console.log("--- unset base URL ---");
console.log(formatResult(PROBES[0], await runProbe(undefined, PROBES[0])));
console.log("");
console.log("--- unreachable backend (127.0.0.1:1) ---");
console.log(formatResult(PROBES[0], await runProbe("http://127.0.0.1:1", PROBES[0])));
