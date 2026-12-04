import { useEffect, useState } from "react";

export type LayoutMode = "wide" | "desktop" | "tablet" | "mobile";

function modeFor(width: number): LayoutMode {
  return width >= 1440 ? "wide" : width >= 1024 ? "desktop" : width >= 768 ? "tablet" : "mobile";
}

export function useLayoutMode(): LayoutMode {
  const [mode, setMode] = useState<LayoutMode>(() => modeFor(window.innerWidth));
  useEffect(() => {
    const on = () => setMode(modeFor(window.innerWidth));
    window.addEventListener("resize", on);
    return () => window.removeEventListener("resize", on);
  }, []);
  return mode;
}

export function useReducedMotion(): boolean {
  const [r, setR] = useState(() => window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  useEffect(() => {
    const q = window.matchMedia("(prefers-reduced-motion: reduce)");
    const on = () => setR(q.matches);
    q.addEventListener("change", on);
    return () => q.removeEventListener("change", on);
  }, []);
  return r;
}
