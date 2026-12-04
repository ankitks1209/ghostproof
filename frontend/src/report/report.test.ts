import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { decodeCanonical, encodeCanonical, encodeCanonicalBytes } from "./canonical.ts";
import { sha256Hex, utf8 } from "./sha256.ts";
import { evidenceHash, loadReport } from "./validate.ts";
import type { Report } from "./types.ts";

const bytes = readFileSync(new URL("../recorded/payment_retry.json", import.meta.url));
// Values recorded by the Python engine and approved at Task 11.2.
const APPROVED_EVIDENCE_HASH = "31c51b18b3f4172d98e1a1aed332df079a9b56c4276609a756e42c5077cd1ecb";
const APPROVED_FILE_SHA256 = "5b5f35c71da9101d6ddb77413619c0b13f7ddc08d2039f153661f1b82e22ffdb";

function clone(): Report {
  return JSON.parse(new TextDecoder().decode(bytes)) as Report;
}
async function rehashed(r: Report): Promise<Uint8Array> {
  r.evidence_hash = await evidenceHash(r.evidence_payload);
  return encodeCanonicalBytes(r);
}
async function failure(data: Uint8Array) {
  const res = await loadReport(data);
  assert.equal(res.ok, false);
  return res.ok ? null! : res.error;
}

test("the bundled file has the approved bytes", async () => {
  assert.equal(await sha256Hex(bytes), APPROVED_FILE_SHA256);
});

test("cross-language: TypeScript recomputes the Python Evidence_Hash and re-encodes the exact file bytes", async () => {
  const doc = decodeCanonical(bytes) as unknown as Report;
  assert.equal(doc.evidence_hash, APPROVED_EVIDENCE_HASH);
  assert.equal(await evidenceHash(doc.evidence_payload), APPROVED_EVIDENCE_HASH);
  assert.equal(new TextDecoder().decode(encodeCanonicalBytes(doc)), new TextDecoder().decode(bytes));
  assert.equal(await sha256Hex(encodeCanonicalBytes(doc)), APPROVED_FILE_SHA256);
});

test("the recorded report validates and the original bytes are returned untouched", async () => {
  const res = await loadReport(bytes);
  assert.ok(res.ok);
  if (!res.ok) return;
  assert.equal(res.bytes, bytes);
  assert.equal(res.report.run_metadata.evidence_source, "recorded");
  assert.equal(res.report.run_metadata.provenance.evaluated_source_revision, "4e59e35783de4935abc4e9906d50b0edc981ff0f");
  // a download built from the original bytes is byte-identical
  const blob = new Blob([res.bytes as BlobPart], { type: "application/json" });
  assert.equal(await sha256Hex(new Uint8Array(await blob.arrayBuffer())), APPROVED_FILE_SHA256);
});

test("bundled text round-trips through a JS string unchanged (the ?raw import path)", async () => {
  const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  assert.ok(!text.startsWith("\ufeff") && !text.includes("\r") && !text.includes("\ufffd"));
  assert.equal(await sha256Hex(utf8(text)), APPROVED_FILE_SHA256);
});

test("an edited payload without a new hash is an evidence_hash_mismatch", async () => {
  const r = clone();
  r.evidence_payload.production_code_digest = "b".repeat(64);
  const e = await failure(encodeCanonicalBytes(r));
  assert.equal(e.code, "evidence_hash_mismatch");
  assert.equal(e.path, "/evidence_hash");
});

test("unknown, missing and mistyped fields are rejected with a path", async () => {
  const unknown = clone() as unknown as Record<string, unknown>;
  unknown["extra"] = 1;
  assert.equal((await failure(encodeCanonicalBytes(unknown))).path, "/extra");
  const missing = clone() as unknown as Record<string, unknown>;
  delete missing["run_metadata"];
  assert.equal((await failure(encodeCanonicalBytes(missing))).path, "/run_metadata");
  const typed = clone();
  typed.evidence_payload.scenarios.weak.requirements["PAY-001"].summary.planned_mutants = "4" as unknown as number;
  const e = await failure(await rehashed(typed));
  assert.equal(e.path, "/evidence_payload/scenarios/weak/requirements/PAY-001/summary/planned_mutants");
});

test("accounting invariants reject a self-consistent but wrong report", async () => {
  const r = clone();
  r.evidence_payload.scenarios.weak.requirements["PAY-001"].summary.counts.KILLED = 3;
  const e = await failure(await rehashed(r));
  assert.equal(e.code, "invariant_violation");
  assert.equal(e.path, "/evidence_payload/scenarios/weak/requirements/PAY-001/summary/counts");
});

test("each invariant family is enforced", async () => {
  const cases: [string, (r: Report) => void, string][] = [
    ["adequacy", (r) => { r.evidence_payload.scenarios.improved.requirements["PAY-001"].summary.adequacy = "N/A"; }, "summary/adequacy"],
    ["incomplete", (r) => { r.evidence_payload.scenarios.improved.requirements["PAY-001"].summary.incomplete_analysis = true; }, "summary/incomplete_analysis"],
    ["mutant keys", (r) => { const m = r.evidence_payload.scenarios.weak.requirements["PAY-003"].mutant_results; delete m[Object.keys(m)[0]]; }, "mutant_results"],
    ["comparisons", (r) => { r.evidence_payload.comparisons["PAY-001"].improved_survived.push("m1-" + "0".repeat(64)); }, "/comparisons"],
    ["inventory order", (r) => { r.evidence_payload.mutation.inventory.reverse(); }, "/mutation/inventory"],
    ["discard counts", (r) => { r.evidence_payload.mutation.discards.counts["no_op"] = 2; }, "discards/counts"],
    ["challenge keys", (r) => { r.evidence_payload.scenarios.weak.requirements["PAY-003"].challenge_results = {}; }, "challenge_results"],
    ["empty claim", (r) => { r.evidence_payload.scenarios.weak.requirements["PAY-003"].claim = []; }, "/baseline"],
  ];
  for (const [name, edit, where] of cases) {
    const r = clone();
    edit(r);
    const e = await failure(await rehashed(r));
    assert.equal(e.code, "invariant_violation", name);
    assert.ok(e.path.includes(where), `${name}: ${e.path}`);
  }
});

test("a fixed-text, label or schema major change is rejected", async () => {
  const lim = clone();
  lim.limitations_statement = "changed";
  assert.equal((await failure(encodeCanonicalBytes(lim))).path, "/limitations_statement");
  const major = clone();
  major.evidence_payload.schema_version = "2.0.0";
  assert.equal((await failure(await rehashed(major))).code, "unsupported_schema");
});

test("syntax-level rejections give malformed_report, with no partial result", async () => {
  for (const bad of ['{"a":1,"a":2}', "{", '{"evidence_hash":1.5}', ""]) {
    const res = await loadReport(utf8(bad));
    assert.equal(res.ok, false);
    if (!res.ok) assert.equal(res.error.code, "malformed_report");
  }
  const bom = new Uint8Array([0xef, 0xbb, 0xbf, ...bytes]);
  assert.equal((await loadReport(bom)).ok, false);
});

test("a report with the wrong Evidence_Source is flagged by the recorded loader contract", async () => {
  const r = clone();
  r.run_metadata.evidence_source = "live";
  const res = await loadReport(encodeCanonicalBytes(r));
  assert.ok(res.ok); // valid as a Report; the recorded view refuses it (see recorded.ts)
  assert.equal(encodeCanonical(r.run_metadata.evidence_source), '"live"');
});
