// Fixture context for the Repository Explorer and Ghost Lens. It comes only from verified sources:
// the bundled Fixture_Snapshot, or byte-exact live sources whose digests equal the Report's recorded digests.
// If verification fails the Report stays valid and the context is withheld with the reasons.

import { sha256Hex, utf8 } from "../report/sha256.ts";
import type { Snapshot } from "../report/snapshot.ts";
import { decodeCanonicalText } from "../report/canonical.ts";
import type { Json } from "../report/canonical.ts";
import type { Report } from "../report/types.ts";

export interface ContextFile { path: string; role: "production" | "weak-test" | "improved-test" | "manifest" }

export interface FixtureContext {
  status: "verified";
  origin: "snapshot" | "live-api";
  note: string;
  files: Record<string, string>;
  list: ContextFile[];
  requirements: { id: string; text: string }[];
  associations: { requirement_id: string; symbols: string[] }[];
}
export type ContextResult = FixtureContext | { status: "withheld"; reasons: string[] };

interface ManifestLike {
  production_files: string[];
  scenarios: { weak: string[]; improved: string[] };
  requirements: { id: string; text: string }[];
  associations: { requirement_id: string; symbols: string[] }[];
}

function fromFiles(files: Record<string, string>, m: ManifestLike, origin: FixtureContext["origin"], note: string, withManifest: boolean): FixtureContext {
  const list: ContextFile[] = [];
  if (withManifest) list.push({ path: "ghostproof-fixture.json", role: "manifest" });
  for (const p of m.production_files) list.push({ path: p, role: "production" });
  for (const p of m.scenarios.weak) list.push({ path: p, role: "weak-test" });
  for (const p of m.scenarios.improved) list.push({ path: p, role: "improved-test" });
  return { status: "verified", origin, note, files, list, requirements: m.requirements, associations: m.associations };
}

export function contextFromSnapshot(snapshot: Snapshot): ContextResult {
  try {
    const doc = decodeCanonicalText(snapshot.files["ghostproof-fixture.json"]) as { [k: string]: Json };
    const sc = doc["scenarios"] as { [k: string]: { [k: string]: Json } };
    const m: ManifestLike = {
      production_files: doc["production_files"] as string[],
      scenarios: { weak: sc["weak"]["test_files"] as string[], improved: sc["improved"]["test_files"] as string[] },
      requirements: doc["requirements"] as { id: string; text: string }[],
      associations: doc["symbol_associations"] as { requirement_id: string; symbols: string[] }[],
    };
    return fromFiles(snapshot.files, m, "snapshot",
      "Verified Fixture_Snapshot: the text matches the digests recorded in this report (a consistency check, not proof of authenticity).", true);
  } catch {
    return { status: "withheld", reasons: ["the snapshot manifest could not be read"] };
  }
}

export interface FixtureDetailResponse {
  requirements: { id: string; text: string }[];
  symbol_associations: { requirement_id: string; symbols: string[] }[];
  controlled_challenge_description: string;
  production_code_sources: Record<string, string>;
  scenario_test_sources: Record<"weak" | "improved", Record<string, string>>;
}

/** Live sources: every file's SHA-256 must equal the Report's recorded File_Digest and the file set must match exactly. */
export async function contextFromApi(detail: FixtureDetailResponse, report: Report): Promise<ContextResult> {
  const files: Record<string, string> = { ...detail.production_code_sources, ...detail.scenario_test_sources.weak, ...detail.scenario_test_sources.improved };
  const want = report.evidence_payload.comparable_inputs.file_digests;
  const reasons: string[] = [];
  const have = Object.keys(files).sort();
  const expected = Object.keys(want).sort();
  if (have.join("\n") !== expected.join("\n")) reasons.push("the fixture files differ from the files recorded in the report");
  for (const [p, text] of Object.entries(files)) {
    if (want[p] !== undefined && (await sha256Hex(utf8(text))) !== want[p]) reasons.push(`digest mismatch: ${p}`);
  }
  if (reasons.length) return { status: "withheld", reasons };
  return fromFiles(files, {
    production_files: Object.keys(detail.production_code_sources),
    scenarios: { weak: Object.keys(detail.scenario_test_sources.weak), improved: Object.keys(detail.scenario_test_sources.improved) },
    requirements: detail.requirements, associations: detail.symbol_associations,
  }, "live-api", "Live sources from the Backend: each file's SHA-256 equals the digest recorded in this report. The manifest itself is not part of the API response.", false);
}
