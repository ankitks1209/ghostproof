// Ghost Lens: where a mutation sits inside a source file, as per-line segments, with up to three underline lanes.

import type { Mutant } from "../report/types.ts";
import { byteToIndex } from "./bytes.ts";

export interface LineSpan { key: string; line: number; start: number; end: number; lane: number }
export interface SegmentSpan { key: string; lane: number }
export interface Segment { text: string; spans: SegmentSpan[] }

export const MAX_LANES = 3;

/** Per-line spans (UTF-16 indexes) for one mutant location. A multi-line span becomes one span per line. */
export function mutantLineSpans(key: string, m: Mutant, lines: string[]): LineSpan[] {
  const { start_line: sl, start_col_byte: sc, end_line: el, end_col_byte: ec } = m.location;
  const out: LineSpan[] = [];
  for (let ln = sl; ln <= el; ln++) {
    const text = lines[ln - 1];
    if (text === undefined) continue;
    const start = ln === sl ? byteToIndex(text, sc) : 0;
    const end = ln === el ? byteToIndex(text, ec) : text.length;
    if (end > start) out.push({ key, line: ln, start, end, lane: 0 });
  }
  return out;
}

/** Assign lanes per line (greedy by start). Spans beyond MAX_LANES are counted as overflow for that line. */
export function assignLanes(spans: LineSpan[]): { spans: LineSpan[]; overflow: Map<number, number> } {
  const byLine = new Map<number, LineSpan[]>();
  for (const s of spans) (byLine.get(s.line) ?? byLine.set(s.line, []).get(s.line)!).push({ ...s });
  const kept: LineSpan[] = [];
  const overflow = new Map<number, number>();
  for (const [line, list] of byLine) {
    list.sort((a, b) => a.start - b.start || a.end - b.end || (a.key < b.key ? -1 : 1));
    const laneEnd: number[] = [];
    for (const s of list) {
      let lane = laneEnd.findIndex((e) => e <= s.start);
      if (lane === -1) lane = laneEnd.length;
      if (lane >= MAX_LANES) { overflow.set(line, (overflow.get(line) ?? 0) + 1); continue; }
      laneEnd[lane] = s.end;
      s.lane = lane;
      kept.push(s);
    }
  }
  return { spans: kept, overflow };
}

/** Cut one line into segments at every span boundary. */
export function segmentLine(text: string, line: number, spans: LineSpan[]): Segment[] {
  const here = spans.filter((s) => s.line === line);
  const cuts = new Set<number>([0, text.length]);
  for (const s of here) { cuts.add(s.start); cuts.add(s.end); }
  const points = [...cuts].sort((a, b) => a - b);
  const out: Segment[] = [];
  for (let i = 0; i + 1 < points.length; i++) {
    const a = points[i];
    const b = points[i + 1];
    if (b <= a) continue;
    out.push({ text: text.slice(a, b), spans: here.filter((s) => s.start <= a && s.end >= b).map((s) => ({ key: s.key, lane: s.lane })) });
  }
  return out.length ? out : [{ text, spans: [] }];
}

/** The changed substring between an original and a mutated line (common prefix and suffix removed). */
export function changedRange(original: string, mutated: string): { start: number; endOriginal: number; endMutated: number } {
  let s = 0;
  while (s < original.length && s < mutated.length && original[s] === mutated[s]) s++;
  let eo = original.length;
  let em = mutated.length;
  while (eo > s && em > s && original[eo - 1] === mutated[em - 1]) { eo--; em--; }
  return { start: s, endOriginal: eo, endMutated: em };
}
