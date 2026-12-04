// One validated report plus its verified (or withheld) fixture context. The Workbench only ever shows ONE of these.

import type { ContextResult } from "./context.ts";
import type { Report } from "../report/types.ts";

export interface EvidenceView {
  origin: "recorded" | "live";
  id: string;
  filename: string;
  report: Report;
  bytes: Uint8Array;
  context: ContextResult;
}
