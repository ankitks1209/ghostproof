// Canonical_JSON for the Frontend: strict decoding and byte-exact encoding.
// Must agree with ghostproof/engine/canonical.py (contract: docs/canonical-json.md).
// Written to run unchanged in the browser and under `node --test` (type stripping): no enums, no parameter properties.

export type Json = null | boolean | number | string | Json[] | { [key: string]: Json };

export const MAX_SAFE_INT = Number.MAX_SAFE_INTEGER; // 2^53 - 1

export class CanonicalError extends Error {
  location: string;
  reason: string;
  constructor(location: string, reason: string) {
    super(`${location || "<root>"}: ${reason}`);
    this.location = location;
    this.reason = reason;
  }
}

function ptr(parent: string, key: string | number): string {
  return parent + "/" + String(key).replace(/~/g, "~0").replace(/\//g, "~1");
}

const LONE_SURROGATE = /[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/;

/** Compare strings by Unicode code point (not UTF-16 code unit), as the Python encoder does. */
export function compareCodePoints(a: string, b: string): number {
  let i = 0;
  let j = 0;
  while (i < a.length && j < b.length) {
    const x = a.codePointAt(i)!;
    const y = b.codePointAt(j)!;
    if (x !== y) return x < y ? -1 : 1;
    i += x > 0xffff ? 2 : 1;
    j += y > 0xffff ? 2 : 1;
  }
  if (i < a.length) return 1;
  if (j < b.length) return -1;
  return 0;
}

const SHORT: Record<string, string> = { '"': '\\"', "\\": "\\\\", "\n": "\\n", "\r": "\\r", "\t": "\\t", "\b": "\\b", "\f": "\\f" };

function encodeString(s: string, loc: string): string {
  if (LONE_SURROGATE.test(s)) throw new CanonicalError(loc, "lone surrogate in string");
  let out = '"';
  for (const ch of s) {
    const short = SHORT[ch];
    if (short !== undefined) out += short;
    else if (ch.charCodeAt(0) < 0x20) out += "\\u" + ch.charCodeAt(0).toString(16).padStart(4, "0");
    else out += ch;
  }
  return out + '"';
}

function encodeValue(v: unknown, loc: string): string {
  if (v === null) return "null";
  if (v === true) return "true";
  if (v === false) return "false";
  if (typeof v === "number") {
    if (!Number.isInteger(v)) throw new CanonicalError(loc, "floats are not allowed");
    if (Math.abs(v) > MAX_SAFE_INT) throw new CanonicalError(loc, "integer outside +/-(2^53-1)");
    return Object.is(v, -0) ? "0" : String(v);
  }
  if (typeof v === "string") return encodeString(v, loc);
  if (Array.isArray(v)) return "[" + v.map((x, i) => encodeValue(x, ptr(loc, i))).join(",") + "]";
  if (typeof v === "object") {
    const o = v as Record<string, unknown>;
    const keys = Object.keys(o).sort(compareCodePoints);
    return "{" + keys.map((k) => encodeString(k, ptr(loc, k)) + ":" + encodeValue(o[k], ptr(loc, k))).join(",") + "}";
  }
  throw new CanonicalError(loc, `unsupported type ${typeof v}`);
}

/** Canonical_JSON text of a value (sorted keys by code point, no whitespace, minimal escaping). */
export function encodeCanonical(value: unknown): string {
  return encodeValue(value, "");
}

export function encodeCanonicalBytes(value: unknown): Uint8Array {
  return new TextEncoder().encode(encodeCanonical(value));
}

// --- strict decoding ---------------------------------------------------------------------------------

/** Strict UTF-8: rejects a byte order mark and invalid sequences. */
export function decodeUtf8Strict(bytes: Uint8Array): string {
  if (bytes.length >= 3 && bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf) {
    throw new CanonicalError("", "byte order mark is not allowed");
  }
  try {
    return new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(bytes);
  } catch {
    throw new CanonicalError("", "invalid UTF-8");
  }
}

const MAX_DEPTH = 256;

class Parser {
  text: string;
  pos = 0;
  constructor(text: string) {
    this.text = text;
  }
  fail(loc: string, reason: string): never {
    throw new CanonicalError(loc, reason);
  }
  ws(): void {
    while (this.pos < this.text.length) {
      const c = this.text[this.pos];
      if (c === " " || c === "\t" || c === "\n" || c === "\r") this.pos++;
      else break;
    }
  }
  value(loc: string, depth: number): Json {
    if (depth > MAX_DEPTH) this.fail("", "nesting too deep");
    this.ws();
    const c = this.text[this.pos];
    if (c === "{") return this.object(loc, depth);
    if (c === "[") return this.array(loc, depth);
    if (c === '"') return this.string(loc);
    if (c === "-" || (c !== undefined && c >= "0" && c <= "9")) return this.number(loc);
    if (this.text.startsWith("true", this.pos)) { this.pos += 4; return true; }
    if (this.text.startsWith("false", this.pos)) { this.pos += 5; return false; }
    if (this.text.startsWith("null", this.pos)) { this.pos += 4; return null; }
    if (this.text.startsWith("NaN", this.pos) || this.text.startsWith("Infinity", this.pos) || this.text.startsWith("-Infinity", this.pos)) {
      this.fail(loc, "non-integer number is not allowed");
    }
    return this.fail("", `malformed JSON at offset ${this.pos}`);
  }
  number(loc: string): number {
    const m = /^-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?/.exec(this.text.slice(this.pos, this.pos + 400));
    if (!m) this.fail("", `malformed JSON at offset ${this.pos}`);
    this.pos += m[0].length;
    if (m[2] !== undefined || m[3] !== undefined) this.fail(loc, "non-integer number is not allowed");
    const big = BigInt(m[0]);
    if (big > BigInt(MAX_SAFE_INT) || big < -BigInt(MAX_SAFE_INT)) this.fail(loc, "integer outside +/-(2^53-1)");
    const n = Number(big);
    return n === 0 ? 0 : n;
  }
  string(loc: string, checkSurrogates = true): string {
    this.pos++; // opening quote
    let out = "";
    for (;;) {
      if (this.pos >= this.text.length) this.fail("", "malformed JSON: unterminated string");
      const c = this.text[this.pos++];
      if (c === '"') break;
      if (c === "\\") {
        const e = this.text[this.pos++];
        if (e === "n") out += "\n";
        else if (e === "r") out += "\r";
        else if (e === "t") out += "\t";
        else if (e === "b") out += "\b";
        else if (e === "f") out += "\f";
        else if (e === '"' || e === "\\" || e === "/") out += e;
        else if (e === "u") {
          const hex = this.text.slice(this.pos, this.pos + 4);
          if (!/^[0-9a-fA-F]{4}$/.test(hex)) this.fail("", "malformed JSON: bad \\u escape");
          out += String.fromCharCode(parseInt(hex, 16));
          this.pos += 4;
        } else this.fail("", "malformed JSON: bad escape");
      } else if (c.charCodeAt(0) < 0x20) {
        this.fail("", "malformed JSON: control character in string");
      } else out += c;
    }
    if (checkSurrogates && LONE_SURROGATE.test(out)) this.fail(loc, "lone surrogate in string");
    return out;
  }
  array(loc: string, depth: number): Json {
    this.pos++;
    const out: Json[] = [];
    this.ws();
    if (this.text[this.pos] === "]") { this.pos++; return out; }
    for (;;) {
      out.push(this.value(ptr(loc, out.length), depth + 1));
      this.ws();
      const c = this.text[this.pos++];
      if (c === ",") continue;
      if (c === "]") return out;
      this.fail("", `malformed JSON at offset ${this.pos - 1}`);
    }
  }
  object(loc: string, depth: number): Json {
    this.pos++;
    const out: { [key: string]: Json } = Object.create(null);
    this.ws();
    if (this.text[this.pos] === "}") { this.pos++; return out; }
    for (;;) {
      this.ws();
      if (this.text[this.pos] !== '"') this.fail("", `malformed JSON at offset ${this.pos}`);
      const key = this.string(loc, false);
      const kl = ptr(loc, key);
      if (LONE_SURROGATE.test(key)) this.fail(kl, "lone surrogate in object key");
      if (Object.prototype.hasOwnProperty.call(out, key)) this.fail(kl, "duplicate object key");
      this.ws();
      if (this.text[this.pos++] !== ":") this.fail("", `malformed JSON at offset ${this.pos - 1}`);
      Object.defineProperty(out, key, { value: this.value(kl, depth + 1), enumerable: true, writable: true, configurable: true });
      this.ws();
      const c = this.text[this.pos++];
      if (c === ",") continue;
      if (c === "}") return out;
      this.fail("", `malformed JSON at offset ${this.pos - 1}`);
    }
  }
}

/** Strictly decode JSON text. Rejects duplicate keys, floats, lone surrogates and out-of-range integers. */
export function decodeCanonicalText(text: string): Json {
  const p = new Parser(text);
  const v = p.value("", 0);
  p.ws();
  if (p.pos !== text.length) throw new CanonicalError("", `malformed JSON: unexpected data at offset ${p.pos}`);
  return v;
}

export function decodeCanonical(bytes: Uint8Array): Json {
  return decodeCanonicalText(decodeUtf8Strict(bytes));
}
