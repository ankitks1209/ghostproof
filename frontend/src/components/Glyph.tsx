import { OUTCOME_CLASS } from "../model/outcomes.ts";
import type { OutcomeClass } from "../model/outcomes.ts";
import type { Outcome } from "../report/types.ts";

/** Hatch pattern shared by every inconclusive glyph. Render once near the root. */
export function GlyphDefs() {
  return (
    <svg width="0" height="0" aria-hidden="true" focusable="false" style={{ position: "absolute" }}>
      <defs>
        <pattern id="gp-hatch" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <line x1="0" y1="0" x2="0" y2="4" stroke="#a8a196" strokeWidth="1.5" />
        </pattern>
      </defs>
    </svg>
  );
}

/** Filled = detected, hollow violet = survivor, hatched = inconclusive, dotted = not executed. */
export function Glyph({ cls }: { cls: OutcomeClass }) {
  return (
    <svg viewBox="0 0 16 16" aria-hidden="true" focusable="false">
      {cls === "inconclusive" ? <circle cx="8" cy="8" r="6" fill="url(#gp-hatch)" className="glyph-inconclusive" />
        : <circle cx="8" cy="8" r="6" className={`glyph-${cls}`} />}
    </svg>
  );
}

export const OutcomeGlyph = ({ outcome }: { outcome: Outcome }) => <Glyph cls={OUTCOME_CLASS[outcome]} />;
