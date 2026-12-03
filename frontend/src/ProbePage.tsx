// GATE A PROBE PAGE. Not the product UI. Replace this file (and App.tsx's use of it)
// with the real Frontend later. No visual design is applied on purpose.
import { useState } from "react";
import { PROBES, formatResult, runProbe, type ProbeName } from "./probe/probeClient";

const API_BASE_URL: string | undefined = import.meta.env.VITE_API_BASE_URL;

type Entry = { state: "loading" } | { state: "done"; text: string };

export function ProbePage() {
  const [entries, setEntries] = useState<Partial<Record<ProbeName, Entry>>>({});

  async function run(name: ProbeName) {
    const spec = PROBES.find((p) => p.name === name)!;
    setEntries((e) => ({ ...e, [name]: { state: "loading" } }));
    const result = await runProbe(API_BASE_URL, spec);
    setEntries((e) => ({ ...e, [name]: { state: "done", text: formatResult(spec, result) } }));
  }

  async function runAll() {
    for (const p of PROBES) await run(p.name);
  }

  return (
    <main>
      <h1>GhostProof Gate A probe page</h1>
      <p>
        This is a deployment feasibility probe, not the GhostProof product UI. It only checks
        static hosting and cross-origin calls to the probe backend.
      </p>
      <h2>Configuration</h2>
      <p role="status">
        {API_BASE_URL
          ? `Backend base URL (VITE_API_BASE_URL, fixed at build time): ${API_BASE_URL}`
          : "VITE_API_BASE_URL is not set. Rebuild the page with VITE_API_BASE_URL set to the backend URL, for example VITE_API_BASE_URL=http://127.0.0.1:8001 npm run build."}
      </p>
      <p>Page origin: {window.location.origin}</p>
      <h2>Probes</h2>
      <p>
        <button type="button" onClick={runAll}>Run all probes in order</button>
      </p>
      {PROBES.map((p) => {
        const entry = entries[p.name];
        return (
          <section key={p.name} aria-labelledby={`h-${p.name}`}>
            <h3 id={`h-${p.name}`}>{p.method} {p.path}</h3>
            <button type="button" onClick={() => run(p.name)} disabled={entry?.state === "loading"}>
              Run {p.name}
            </button>
            <p role="status">
              {entry === undefined
                ? "Not run yet."
                : entry.state === "loading"
                  ? "Loading..."
                  : "Finished."}
            </p>
            {entry?.state === "done" && <pre>{entry.text}</pre>}
          </section>
        );
      })}
    </main>
  );
}
