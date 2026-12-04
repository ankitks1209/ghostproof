import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { byteToIndex, indexToByte, splitLines, utf8Length } from "./bytes.ts";
import { assignLanes, changedRange, mutantLineSpans, segmentLine } from "./lens.ts";
import { buildFlow } from "./flow.ts";
import { buildWorkbench, strandsFor } from "./workbench.ts";
import { initialSelection, isGhost, nextGhostKey, reduceSelection, stepKey } from "./selection.ts";
import { shortcutFor } from "./shortcuts.ts";
import { OUTCOME_CLASS } from "./outcomes.ts";
import { contextFromApi, contextFromSnapshot } from "./context.ts";
import { initialBackend, reduceBackend, describeBackend } from "../api/availability.ts";
import { verifySnapshot, reconstructMutatedFile } from "../report/snapshot.ts";
import { loadReport } from "../report/validate.ts";
import { OUTCOMES } from "../report/types.ts";
import type { Report } from "../report/types.ts";
import { sha256Hex, utf8 } from "../report/sha256.ts";

const reportBytes = readFileSync(new URL("../recorded/payment_retry.json", import.meta.url));
const snapBytes = readFileSync(new URL("../recorded/payment_retry.snapshot.json", import.meta.url));
async function load(): Promise<Report> {
  const r = await loadReport(reportBytes);
  assert.ok(r.ok);
  return (r as { ok: true; report: Report }).report;
}

// --- bytes --------------------------------------------------------------------------------------
test("UTF-8 byte offsets convert to UTF-16 indexes for ASCII, accents, CJK and astral characters", () => {
  const line = "x = 'é€日😀' == y";
  const eq = line.indexOf("==");
  const byteEq = utf8Length(line.slice(0, eq));
  assert.ok(byteEq > eq); // multi-byte characters make byte columns larger than string indexes
  assert.equal(byteToIndex(line, byteEq), eq);
  assert.equal(indexToByte(line, eq), byteEq);
  assert.equal(byteToIndex("abc", 99), 3);
  assert.equal(byteToIndex("abc", 0), 0);
  // an astral character takes two UTF-16 units and four bytes
  assert.equal(byteToIndex("😀a", 4), 2);
  assert.equal(byteToIndex("é", 1), 1); // inside a character rounds up to the next boundary, never splits a code point
});

test("splitLines agrees with Python's splitlines on LF, CRLF and CR, and a missing final newline", () => {
  assert.deepEqual(splitLines("a\nb\r\nc\rd"), ["a", "b", "c", "d"]);
  assert.deepEqual(splitLines("a\n"), ["a"]);
  assert.deepEqual(splitLines(""), []);
});

// --- lens -----------------------------------------------------------------------------------------
test("mutant spans are located in the verified source for every recorded mutant", async () => {
  const report = await load();
  const v = await verifySnapshot(snapBytes, report);
  assert.ok(v.verified);
  if (!v.verified) return;
  const wb = buildWorkbench(report);
  for (const s of wb.strands) {
    const m = s.mutant!;
    const lines = splitLines(v.snapshot.files[m.file]);
    const spans = mutantLineSpans(s.key, m, lines);
    assert.ok(spans.length >= 1, m.mutant_id);
    const text = spans.map((sp) => lines[sp.line - 1].slice(sp.start, sp.end)).join("\n");
    assert.ok(m.diff.original_lines.join("\n").includes(text.split("\n")[0]), `${m.mutant_id}: "${text}"`);
  }
});

test("underline lanes: at most three per line, overflow is counted", () => {
  const mk = (key: string, start: number, end: number) => ({ key, line: 1, start, end, lane: 0 });
  const { spans, overflow } = assignLanes([mk("a", 0, 10), mk("b", 2, 8), mk("c", 3, 5), mk("d", 4, 6), mk("e", 20, 30)]);
  assert.ok(spans.every((s) => s.lane < 3));
  assert.equal(overflow.get(1), 1);
  assert.equal(spans.find((s) => s.key === "e")!.lane, 0); // a lane is reused once the earlier span ends
  const segs = segmentLine("0123456789", 1, [mk("a", 2, 6)].map((s) => ({ ...s, lane: 0 })));
  assert.deepEqual(segs.map((s) => [s.text, s.spans.length]), [["01", 0], ["2345", 1], ["6789", 0]]);
});

test("changedRange finds the exact change", () => {
  assert.deepEqual(changedRange("if a < b:", "if a <= b:"), { start: 6, endOriginal: 6, endMutated: 7 });
  assert.deepEqual(changedRange("same", "same"), { start: 4, endOriginal: 4, endMutated: 4 });
});

// --- workbench and flow ---------------------------------------------------------------------------------
test("the workbench reconciles with the report summary and keeps CC-1 out of the totals", async () => {
  const report = await load();
  const wb = buildWorkbench(report);
  assert.equal(wb.uniqueMutants, 6);
  assert.deepEqual(wb.requirements, ["PAY-001", "PAY-003"]);
  assert.equal(wb.strands.length, 6); // one strand per mutant per associated requirement (each belongs to one here)
  assert.equal(wb.challenges.length, 1);
  assert.ok(wb.strands.every((s) => s.kind === "mutant"));
  for (const c of wb.counts) {
    const n = wb.strands.filter((s) => s.requirement === c.requirement).length;
    assert.equal(n, c.planned);
    for (const suite of ["weak", "improved"] as const) {
      const tally: Record<string, number> = {};
      for (const s of strandsFor(wb, c.requirement)) tally[s[suite].outcome] = (tally[s[suite].outcome] ?? 0) + 1;
      for (const o of OUTCOMES) assert.equal(c.perSuite[suite].counts[o], tally[o] ?? 0);
    }
  }
  const groups = wb.groups("all");
  assert.deepEqual(groups.map((g) => g.symbol), ["RetryPolicy.is_transient", "RetryPolicy.should_retry"]);
});

test("Evidence Flow: one strand per mutant and requirement, a full 11x11 matrix, hidden zero nodes, CC-1 excluded", async () => {
  const wb = buildWorkbench(await load());
  const f = buildFlow(wb.strands);
  assert.equal(f.total, 6);
  assert.equal(f.matrix.length, 121);
  assert.equal(f.matrix.reduce((n, c) => n + c.count, 0), 6);
  assert.deepEqual(f.left.map((n) => [n.outcome, n.strands.length]), [["KILLED", 3], ["SURVIVED", 3]]);
  assert.deepEqual(f.right.map((n) => [n.outcome, n.strands.length]), [["KILLED", 6]]);
  const t = Object.fromEntries(f.transitions.map((x) => [`${x.from}>${x.to}`, x.strands.length]));
  assert.deepEqual(t, { "KILLED>KILLED": 3, "SURVIVED>KILLED": 3 });
  assert.ok(f.matrix.every((c) => c.strands.every((s) => s.kind === "mutant")));
  assert.equal(buildFlow(wb.challenges).total, 1);
});

test("Evidence Flow supports every outcome pair, including inconclusive and not-executed ones", () => {
  const fake = (w: string, i: string) => ({ key: `${w}-${i}`, kind: "mutant", requirement: "R", id: "x", symbol: "s", weak: { outcome: w }, improved: { outcome: i } });
  const strands = OUTCOMES.flatMap((w) => OUTCOMES.map((i) => fake(w, i))) as never[];
  const f = buildFlow(strands);
  assert.equal(f.transitions.length, 121);
  assert.equal(f.left.length, 11);
  assert.equal(f.right.length, 11);
  assert.ok(OUTCOMES.every((o) => o in OUTCOME_CLASS));
});

// --- selection ---------------------------------------------------------------------------------------------
test("selection: initial choice, stepping, ghosts, and reset on a new report", async () => {
  const wb = buildWorkbench(await load());
  const init = initialSelection(wb.strands);
  const first = wb.strands.find((s) => s.key === init.strandKey)!;
  assert.equal(first.weak.outcome, "SURVIVED");
  assert.equal(first.improved.outcome, "KILLED");
  let k = init.strandKey;
  const seen = new Set<string>();
  for (let i = 0; i < wb.strands.length; i++) { k = stepKey(wb.strands, k, 1); seen.add(k!); }
  assert.equal(seen.size, wb.strands.length);
  assert.equal(stepKey(wb.strands, k, -1) !== k, true);
  const ghost = nextGhostKey(wb.strands, init.strandKey, "weak")!;
  assert.ok(isGhost(wb.strands.find((s) => s.key === ghost)!, "weak"));
  assert.equal(nextGhostKey(wb.strands, null, "improved"), null); // improved has no survivors in this report
  const changed = reduceSelection(reduceSelection(init, { type: "suite", suite: "weak" }), { type: "view", view: "mutated" });
  assert.equal(changed.suite, "weak");
  assert.deepEqual(initialSelection(wb.strands), init); // a new report starts from the same defined initial state
  assert.equal(reduceSelection(init, { type: "lens" }).lens, false);
});

// --- shortcuts -----------------------------------------------------------------------------------------------------
test("shortcuts: single keys can be disabled and never fire in text fields or with modifiers", () => {
  const base = { singleKeyEnabled: true };
  assert.equal(shortcutFor({ key: "n", ...base }), "next");
  assert.equal(shortcutFor({ key: "g", ...base }), "next-ghost");
  assert.equal(shortcutFor({ key: "n", singleKeyEnabled: false }), null);
  assert.equal(shortcutFor({ key: "n", targetTag: "INPUT", ...base }), null);
  assert.equal(shortcutFor({ key: "n", targetTag: "select", ...base }), null);
  assert.equal(shortcutFor({ key: "n", editable: true, ...base }), null);
  assert.equal(shortcutFor({ key: "n", ctrlKey: true, ...base }), null);
  assert.equal(shortcutFor({ key: "n", metaKey: true, ...base }), null);
  assert.equal(shortcutFor({ key: "F6", singleKeyEnabled: false }), "region-next");
  assert.equal(shortcutFor({ key: "F6", shiftKey: true, singleKeyEnabled: false }), "region-previous");
  assert.equal(shortcutFor({ key: "Escape", targetTag: "INPUT", singleKeyEnabled: false }), "escape");
});

// --- context ---------------------------------------------------------------------------------------------------------
test("fixture context is built from the verified snapshot", async () => {
  const report = await load();
  const v = await verifySnapshot(snapBytes, report);
  assert.ok(v.verified);
  if (!v.verified) return;
  const ctx = contextFromSnapshot(v.snapshot);
  assert.equal(ctx.status, "verified");
  if (ctx.status !== "verified") return;
  assert.deepEqual(ctx.list.map((f) => f.role), ["manifest", "production", "weak-test", "improved-test"]);
  assert.deepEqual(ctx.associations.map((a) => a.requirement_id), ["PAY-001", "PAY-003"]);
});

test("live sources are accepted only when every digest matches the report", async () => {
  const report = await load();
  const v = await verifySnapshot(snapBytes, report);
  assert.ok(v.verified);
  if (!v.verified) return;
  const f = v.snapshot.files;
  const detail = {
    requirements: [], symbol_associations: [], controlled_challenge_description: "d",
    production_code_sources: { "payment/retry.py": f["payment/retry.py"] },
    scenario_test_sources: { weak: { "tests_weak/test_retry.py": f["tests_weak/test_retry.py"] }, improved: { "tests_improved/test_retry.py": f["tests_improved/test_retry.py"] } },
  };
  assert.equal((await contextFromApi(detail, report)).status, "verified");
  const tampered = structuredClone(detail);
  tampered.production_code_sources["payment/retry.py"] += "\n";
  const bad = await contextFromApi(tampered, report);
  assert.equal(bad.status, "withheld");
  const extra = structuredClone(detail);
  (extra.production_code_sources as Record<string, string>)["extra.py"] = "x";
  assert.equal((await contextFromApi(extra, report)).status, "withheld");
});

test("whole-file mutated views exist only when the hash verifies", async () => {
  const report = await load();
  const v = await verifySnapshot(snapBytes, report);
  assert.ok(v.verified);
  if (!v.verified) return;
  for (const m of report.evidence_payload.mutation.inventory) assert.ok(await reconstructMutatedFile(v.snapshot, m));
  const c = report.evidence_payload.controlled_challenges[0];
  const asMutant = { file: "payment/retry.py", diff: c.diff!, mutant_source_sha256: c.source_sha256! } as never;
  const cc = await reconstructMutatedFile(v.snapshot, asMutant);
  assert.ok(cc);
  assert.equal(await sha256Hex(utf8(cc!)), c.source_sha256);
});

// --- availability state machine --------------------------------------------------------------------------------------------
test("availability and run state machine", () => {
  let s = initialBackend(1000);
  assert.equal(s.availability.kind, "starting");
  assert.match(describeBackend(s), /Recorded evidence stays available/);
  s = reduceBackend(s, { type: "health-timeout" });
  assert.equal(s.availability.kind, "unavailable");
  s = reduceBackend(s, { type: "retry", now: 2000 });
  assert.equal(s.availability.kind, "starting");
  s = reduceBackend(s, { type: "health-ok", version: "0.1.0", revision: "abc" });
  assert.equal(s.availability.kind, "live");
  assert.equal(reduceBackend(s, { type: "health-timeout" }).availability.kind, "live"); // a late timeout never overrides a live backend
  s = reduceBackend(s, { type: "run-requested" });
  s = reduceBackend(s, { type: "run-busy", activeRunId: "r1" });
  assert.equal(s.run.kind, "busy");
  s = reduceBackend(reduceBackend(s, { type: "dismiss" }), { type: "run-accepted", runId: "r2" });
  assert.equal(describeBackend(s), "Run accepted. Waiting for the first status.");
  s = reduceBackend(s, { type: "status", runId: "r2", status: "running", finished: 3, planned: 22 });
  assert.equal(describeBackend(s), "Running: 3 of 22 executions finished.");
  assert.equal(reduceBackend(s, { type: "status", runId: "other", status: "completed", finished: 1, planned: 1 }), s);
  assert.equal(reduceBackend(s, { type: "status", runId: "r2", status: "completed", finished: 22, planned: 22 }).run.kind, "completed");
  const failed = reduceBackend(s, { type: "status", runId: "r2", status: "failed", finished: 5, planned: 22, reason: "run deadline exceeded", errorCode: "run_deadline_exceeded" });
  assert.equal(failed.run.kind === "failed" && failed.run.hasReport, true);
  const noReport = reduceBackend(s, { type: "status", runId: "r2", status: "failed", finished: 0, planned: 0, reason: "baseline collection error", errorCode: "baseline_collection_error" });
  assert.equal(noReport.run.kind === "failed" && noReport.run.hasReport, false);
  assert.match(describeBackend(reduceBackend(s, { type: "http-error", status: 503, message: "down" })), /HTTP 503: down/);
});
