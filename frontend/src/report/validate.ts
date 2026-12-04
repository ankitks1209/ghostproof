// Strict Report loading: Canonical_JSON syntax, schema, Evidence_Hash recomputation (Web Crypto), accounting
// invariants. Returns either a validated Report or a read failure, never partial results (Requirements 17.10, 17.11).

import { CanonicalError, decodeCanonical, encodeCanonicalBytes } from "./canonical.ts";
import { checkInvariants } from "./invariants.ts";
import reportSchema from "../../../contracts/report.schema.json" with { type: "json" };
import { validateSchema } from "./schema.ts";
import type { Schema } from "./schema.ts";
import { sha256Hex } from "./sha256.ts";
import { ReportError } from "./types.ts";
import type { Report } from "./types.ts";

export const SUPPORTED_SCHEMA_MAJOR = 1;

export type LoadResult =
  | { ok: true; report: Report; bytes: Uint8Array }
  | { ok: false; error: ReportError };

export async function evidenceHash(payload: unknown): Promise<string> {
  return sha256Hex(encodeCanonicalBytes(payload));
}

/** Validate the already-decoded document. Throws ReportError. */
export async function validateReport(doc: unknown): Promise<Report> {
  validateSchema(doc, reportSchema as unknown as Schema, "");
  const report = doc as Report;
  const major = Number(report.evidence_payload.schema_version.split(".")[0]);
  if (major !== SUPPORTED_SCHEMA_MAJOR) {
    throw new ReportError("/evidence_payload/schema_version", `unsupported schema major version ${major}`, "unsupported_schema");
  }
  if ((await evidenceHash(report.evidence_payload)) !== report.evidence_hash) {
    throw new ReportError("/evidence_hash", "does not equal the SHA-256 of the Canonical_JSON Evidence_Payload", "evidence_hash_mismatch");
  }
  checkInvariants(report);
  return report;
}

/** Load a Report from its exact bytes. The original bytes are returned untouched for download. */
export async function loadReport(bytes: Uint8Array): Promise<LoadResult> {
  try {
    const doc = decodeCanonical(bytes);
    return { ok: true, report: await validateReport(doc), bytes };
  } catch (e) {
    if (e instanceof ReportError) return { ok: false, error: e };
    if (e instanceof CanonicalError) return { ok: false, error: new ReportError(e.location, e.reason, "malformed_report") };
    return { ok: false, error: new ReportError("", "unexpected error while reading the report", "read_failure") };
  }
}
