import { useEffect, useState } from "react";
import { ProbePage } from "./ProbePage";
import { RecordedEvidencePage } from "./RecordedEvidencePage.tsx";

// Task 14 decides the real interface. Until then: recorded evidence (no Backend needed) and the Gate A probe at #probe.
export function App() {
  const [hash, setHash] = useState(window.location.hash);
  useEffect(() => {
    const on = () => setHash(window.location.hash);
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  return hash === "#probe" ? <ProbePage /> : <RecordedEvidencePage />;
}
