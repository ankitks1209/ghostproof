// Keyboard shortcuts. Every shortcut has a visible control. Single-key shortcuts can be turned off and never fire
// while typing in a field or when a modifier key is held.

export type ShortcutAction =
  | "next" | "previous" | "next-ghost" | "lens" | "weak" | "both" | "improved" | "toggle-view" | "help" | "escape"
  | "region-next" | "region-previous";

export interface KeyInfo {
  key: string;
  shiftKey?: boolean;
  ctrlKey?: boolean;
  metaKey?: boolean;
  altKey?: boolean;
  targetTag?: string;
  editable?: boolean;
  singleKeyEnabled: boolean;
}

export const SINGLE_KEYS: { key: string; action: ShortcutAction; label: string }[] = [
  { key: "n", action: "next", label: "Next mutant" },
  { key: "p", action: "previous", label: "Previous mutant" },
  { key: "g", action: "next-ghost", label: "Next ghost (surviving mutant)" },
  { key: "l", action: "lens", label: "Toggle the Lens" },
  { key: "w", action: "weak", label: "Weak suite" },
  { key: "b", action: "both", label: "Both suites" },
  { key: "i", action: "improved", label: "Improved suite" },
  { key: "o", action: "toggle-view", label: "Original or Mutated source" },
  { key: "?", action: "help", label: "Shortcut help" },
];

export function shortcutFor(k: KeyInfo): ShortcutAction | null {
  if (k.key === "F6") return k.shiftKey ? "region-previous" : "region-next";
  const typing = k.editable || ["INPUT", "TEXTAREA", "SELECT"].includes((k.targetTag ?? "").toUpperCase());
  if (k.key === "Escape") return "escape";
  if (typing || k.ctrlKey || k.metaKey || k.altKey || !k.singleKeyEnabled) return null;
  return SINGLE_KEYS.find((s) => s.key === k.key)?.action ?? null;
}
