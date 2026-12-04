// Fixture_Snapshot verification (K1, Requirements 18.12 to 18.15) and the whole-file mutated view (K2).
// Revision equality is necessary but not sufficient: every digest check must also pass.
// A verified snapshot shows consistency with the Report's recorded digests, not authenticity.

import { CanonicalError, compareCodePoints, decodeCanonical } from "./canonical.ts";
import { sha256Hex, utf8 } from "./sha256.ts";
import type { Json } from "./canonical.ts";
import type { Mutant, Report } from "./types.ts";

export const MANIFEST_PATH = "ghostproof-fixture.json";
const FIELDS = ["snapshot_version", "fixture_id", "evaluated_source_revision", "manifest_digest", "production_code_digest", "file_digests", "files"];

export interface Snapshot {
  fixture_id: string;
  evaluated_source_revision: string;
  files: Record<string, string>;
}

export type SnapshotResult =
  | { verified: true; snapshot: Snapshot }
  | { verified: false; problems: string[] };

function safePath(p: string): boolean {
  return p.length > 0 && !p.startsWith("/") && !p.includes("\\") && !p.includes("\0") && !/^[A-Za-z]:/.test(p) &&
    p.split("/").every((part) => part !== "" && part !== "." && part !== "..");
}

function isRecord(v: unknown): v is Record<string, Json> {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}

const same = (a: string[], b: string[]): boolean => a.length === b.length && a.every((x, i) => x === b[i]);

async function productionDigest(files: Record<string, string>, production: string[]): Promise<string> {
  const rels = [...production].sort((a, b) => compareCodePoints(a, b));
  let text = "";
  for (const rel of rels) text += `${rel}\n${await sha256Hex(utf8(files[rel]))}\n`;
  return sha256Hex(utf8(text));
}

/** Verify snapshot bytes against a validated Report. Never throws. A failure withholds fixture context only. */
export async function verifySnapshot(bytes: Uint8Array, report: Report): Promise<SnapshotResult> {
  const problems: string[] = [];
  let snap: Json;
  try {
    snap = decodeCanonical(bytes);
  } catch (e) {
    return { verified: false, problems: [`snapshot is not strict JSON: ${e instanceof CanonicalError ? e.message : "unreadable"}`] };
  }
  if (!isRecord(snap) || !same(Object.keys(snap).sort(), [...FIELDS].sort())) {
    return { verified: false, problems: ["snapshot fields are not exactly " + FIELDS.join(", ")] };
  }
  const files = snap["files"];
  const declared = snap["file_digests"];
  if (snap["snapshot_version"] !== 1) problems.push("unsupported snapshot_version");
  if (!isRecord(files) || !isRecord(declared) || !Object.values(files).every((v) => typeof v === "string")) {
    return { verified: false, problems: [...problems, "files and file_digests must be objects of strings"] };
  }
  const text = files as Record<string, string>;
  const ci = report.evidence_payload.comparable_inputs;
  if (snap["fixture_id"] !== ci.fixture_id) problems.push("fixture_id differs from the Report");
  if (snap["evaluated_source_revision"] !== report.run_metadata.provenance.evaluated_source_revision) {
    problems.push("evaluated_source_revision differs from the Report");
  }
  const bad = Object.keys(text).filter((p) => !safePath(p)).sort();
  if (bad.length) problems.push("invalid paths: " + bad.join(", "));
  if (Object.values(text).some((v) => v.includes("\ufffd"))) problems.push("text contains a replacement character");
  if (!(MANIFEST_PATH in text)) return { verified: false, problems: [...problems, "manifest text is missing"] };

  let manifest: Json;
  try {
    manifest = decodeCanonical(utf8(text[MANIFEST_PATH]));
  } catch {
    return { verified: false, problems: [...problems, "snapshot manifest is not strict JSON"] };
  }
  const allowed = isRecord(manifest) && Array.isArray(manifest["allowed_files"]) ? (manifest["allowed_files"] as string[]) : null;
  const production = isRecord(manifest) && Array.isArray(manifest["production_files"]) ? (manifest["production_files"] as string[]) : null;
  if (!allowed || !production) return { verified: false, problems: [...problems, "snapshot manifest has no allowed_files or production_files"] };
  if (!same(Object.keys(text).sort(compareCodePoints), [...allowed].sort(compareCodePoints))) {
    const extra = Object.keys(text).filter((p) => !allowed.includes(p));
    const missing = allowed.filter((p) => !(p in text));
    problems.push(`file set differs from Allowed_Files (unexpected: ${extra.join(", ") || "none"}, missing: ${missing.join(", ") || "none"})`);
  }
  if (production.some((p) => !(p in text))) return { verified: false, problems: [...problems, "a production file is missing"] };

  const recomputed: Record<string, string> = {};
  for (const [p, v] of Object.entries(text)) if (p !== MANIFEST_PATH) recomputed[p] = await sha256Hex(utf8(v));
  const manifestDigest = await sha256Hex(utf8(text[MANIFEST_PATH]));
  if (manifestDigest !== ci.manifest_digest || snap["manifest_digest"] !== ci.manifest_digest) problems.push("manifest digest differs from the Report");
  const sortKeys = (o: Record<string, unknown>): string[] => Object.keys(o).sort(compareCodePoints);
  const digestsMatch = (o: Record<string, unknown>): boolean =>
    same(sortKeys(o), sortKeys(ci.file_digests)) && sortKeys(o).every((k) => o[k] === ci.file_digests[k]);
  if (!digestsMatch(recomputed) || !digestsMatch(declared)) problems.push("file digests differ from the Report");
  const prod = await productionDigest(text, production);
  if (prod !== report.evidence_payload.production_code_digest || snap["production_code_digest"] !== report.evidence_payload.production_code_digest) {
    problems.push("production-code digest differs from the Report");
  }
  if (problems.length) return { verified: false, problems };
  return { verified: true, snapshot: { fixture_id: String(snap["fixture_id"]), evaluated_source_revision: String(snap["evaluated_source_revision"]), files: text } };
}

// --- K2: whole-file mutated view ---------------------------------------------------------------------------

function splitKeepingTerminators(text: string): string[] {
  const lines: string[] = [];
  let start = 0;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (c === "\n" || c === "\r") {
      if (c === "\r" && text[i + 1] === "\n") i++;
      lines.push(text.slice(start, i + 1));
      start = i + 1;
    }
  }
  if (start < text.length) lines.push(text.slice(start));
  return lines;
}

/** Rebuild the complete mutated file from the verified snapshot text and the Mutant's diff, keeping every
 * original line terminator. Returns the text only when its UTF-8 bytes hash to `mutant_source_sha256`;
 * otherwise null and the caller shows the changed lines only. */
export async function reconstructMutatedFile(snapshot: Snapshot, mutant: Mutant): Promise<string | null> {
  const original = snapshot.files[mutant.file];
  if (original === undefined) return null;
  const lines = splitKeepingTerminators(original);
  const { first_line: first, original_lines: before, mutated_lines: after } = mutant.diff;
  if (after.length !== before.length || first < 1 || first - 1 + before.length > lines.length) return null;
  const terminator = (l: string): string => (l.endsWith("\r\n") ? "\r\n" : l.endsWith("\n") ? "\n" : l.endsWith("\r") ? "\r" : "");
  for (let i = 0; i < before.length; i++) {
    const cur = lines[first - 1 + i];
    if (cur.slice(0, cur.length - terminator(cur).length) !== before[i]) return null;
    lines[first - 1 + i] = after[i] + terminator(cur);
  }
  const rebuilt = lines.join("");
  return (await sha256Hex(utf8(rebuilt))) === mutant.mutant_source_sha256 ? rebuilt : null;
}
