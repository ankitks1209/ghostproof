import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { decodeCanonical, encodeCanonicalBytes } from "./canonical.ts";
import { sha256Hex, utf8 } from "./sha256.ts";
import { reconstructMutatedFile, verifySnapshot } from "./snapshot.ts";
import { loadReport } from "./validate.ts";
import type { Json } from "./canonical.ts";
import type { Report } from "./types.ts";

const reportBytes = readFileSync(new URL("../recorded/payment_retry.json", import.meta.url));
const snapBytes = readFileSync(new URL("../recorded/payment_retry.snapshot.json", import.meta.url));
const APPROVED_SNAPSHOT_SHA256 = "377b2568688e493d097b4a677946ec5f60909cc9763332a0ef3a4d7397610218";

async function report(): Promise<Report> {
  const r = await loadReport(reportBytes);
  assert.ok(r.ok);
  return (r as { ok: true; report: Report }).report;
}
function edited(fn: (s: Record<string, any>) => void): Uint8Array {
  const s = decodeCanonical(snapBytes) as Record<string, any>;
  fn(s);
  return encodeCanonicalBytes(s as Json);
}
async function problems(data: Uint8Array): Promise<string[]> {
  const res = await verifySnapshot(data, await report());
  assert.equal(res.verified, false);
  return res.verified ? [] : res.problems;
}

test("the bundled snapshot has the approved bytes and verifies against the report", async () => {
  assert.equal(await sha256Hex(snapBytes), APPROVED_SNAPSHOT_SHA256);
  const res = await verifySnapshot(snapBytes, await report());
  assert.ok(res.verified);
});

test("revision equality alone is not sufficient", async () => {
  const p = await problems(edited((s) => { s.files["payment/retry.py"] = s.files["payment/retry.py"].replace("= 3", "= 9"); }));
  assert.ok(p.some((x) => x.includes("digest")));
  assert.ok(!p.some((x) => x.includes("revision")));
});

test("revision, fixture id, extra and missing files, bad paths and replacement characters are rejected", async () => {
  assert.ok((await problems(edited((s) => { s.evaluated_source_revision = "1".repeat(40); }))).some((x) => x.includes("revision")));
  assert.ok((await problems(edited((s) => { s.fixture_id = "other"; }))).some((x) => x.includes("fixture_id")));
  assert.ok((await problems(edited((s) => { s.files["extra.py"] = "x"; }))).some((x) => x.includes("unexpected")));
  assert.ok((await problems(edited((s) => { delete s.files["tests_weak/test_retry.py"]; }))).some((x) => x.includes("missing")));
  for (const bad of ["../x.py", "/etc/passwd", "a\\b", "a//b", "./a", "C:/x"]) {
    assert.ok((await problems(edited((s) => { s.files[bad] = "x"; }))).some((x) => x.includes("invalid paths")), bad);
  }
  assert.ok((await problems(edited((s) => { s.files["payment/retry.py"] += "\ufffd"; }))).some((x) => x.includes("replacement character")));
});

test("declared digests cannot hide changed text; unknown fields and duplicate keys are rejected", async () => {
  assert.ok((await problems(edited((s) => { s.files["tests_weak/test_retry.py"] += "\n#"; }))).some((x) => x.includes("digests differ")));
  assert.ok((await problems(edited((s) => { s.extra = 1; }))).length > 0);
  const dup = utf8(new TextDecoder().decode(snapBytes).replace('"files":{', '"files":{"a.py":"1","a.py":"2",'));
  assert.ok((await problems(dup)).length > 0);
  assert.ok((await problems(new Uint8Array([0xef, 0xbb, 0xbf, ...snapBytes]))).length > 0);
});

test("a failed snapshot never invalidates the report", async () => {
  const bad = await verifySnapshot(utf8("{}"), await report());
  assert.equal(bad.verified, false);
  assert.ok((await loadReport(reportBytes)).ok);
});

test("K2: the whole-file mutated view is rebuilt for every mutant and hashes to mutant_source_sha256", async () => {
  const rep = await report();
  const res = await verifySnapshot(snapBytes, rep);
  assert.ok(res.verified);
  if (!res.verified) return;
  const inventory = rep.evidence_payload.mutation.inventory;
  assert.equal(inventory.length, 6);
  for (const m of inventory) {
    const text = await reconstructMutatedFile(res.snapshot, m);
    assert.ok(text !== null, m.mutant_id);
    assert.equal(await sha256Hex(utf8(text!)), m.mutant_source_sha256);
    assert.notEqual(text, res.snapshot.files[m.file]);
  }
});

test("K2: a mismatching diff gives no whole-file view (changed lines only)", async () => {
  const rep = await report();
  const res = await verifySnapshot(snapBytes, rep);
  assert.ok(res.verified);
  if (!res.verified) return;
  const m = structuredClone(rep.evidence_payload.mutation.inventory[0]);
  m.diff.mutated_lines = m.diff.mutated_lines.map((l) => l + " ");
  assert.equal(await reconstructMutatedFile(res.snapshot, m), null);
  const wrongLines = structuredClone(rep.evidence_payload.mutation.inventory[0]);
  wrongLines.diff.original_lines = ["not the source"];
  assert.equal(await reconstructMutatedFile(res.snapshot, wrongLines), null);
  const unknownFile = structuredClone(rep.evidence_payload.mutation.inventory[0]);
  unknownFile.file = "missing.py";
  assert.equal(await reconstructMutatedFile(res.snapshot, unknownFile), null);
});

test("K2: CRLF terminators are preserved when rebuilding", async () => {
  const text = "a = 1\r\nb = 2\r\nc = 3";
  const snapshot = { fixture_id: "x", evaluated_source_revision: "r", files: { "m.py": text } };
  const mutated = "a = 1\r\nb = 9\r\nc = 3";
  const mutant = { mutant_id: "m1-" + "0".repeat(64), file: "m.py", mutant_source_sha256: await sha256Hex(utf8(mutated)),
    diff: { first_line: 2, original_lines: ["b = 2"], mutated_lines: ["b = 9"] } } as never;
  assert.equal(await reconstructMutatedFile(snapshot, mutant), mutated);
});
