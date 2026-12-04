// How each of the 11 exact outcome codes is drawn. Meaning never depends on colour alone: every class has its own
// shape or line style and every glyph carries the exact outcome code in its accessible name.

import type { Outcome } from "../report/types.ts";

export type OutcomeClass = "detected" | "survivor" | "inconclusive" | "not-executed";

export const OUTCOME_CLASS: Record<Outcome, OutcomeClass> = {
  KILLED: "detected",
  SURVIVED: "survivor",
  INVALID_MUTANT: "inconclusive",
  TIMEOUT: "inconclusive",
  INFRASTRUCTURE_ERROR: "inconclusive",
  COLLECTION_ERROR: "inconclusive",
  TEST_ERROR: "inconclusive",
  INCOMPLETE_EXECUTION: "inconclusive",
  NO_EXECUTED_TESTS: "inconclusive",
  EMPTY_CLAIM: "not-executed",
  NOT_RUN: "not-executed",
};

export const CLASS_LABEL: Record<OutcomeClass, string> = {
  detected: "detected by the claimed tests",
  survivor: "not detected by the claimed tests",
  inconclusive: "inconclusive",
  "not-executed": "not executed",
};

/** Short text mark used in the Both-mode gutter and in tables, so colour is never the only cue. */
export const CLASS_MARK: Record<OutcomeClass, string> = { detected: "●", survivor: "○", inconclusive: "▨", "not-executed": "·" };

export function outcomeClass(o: Outcome): OutcomeClass {
  return OUTCOME_CLASS[o];
}
