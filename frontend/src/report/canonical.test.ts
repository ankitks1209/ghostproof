import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { CanonicalError, compareCodePoints, decodeCanonical, decodeCanonicalText, encodeCanonical } from "./canonical.ts";
import { utf8 } from "./sha256.ts";

interface Vector { name: string; input: string; canonical?: string; error?: boolean; location?: string }
const vectors = JSON.parse(new TextDecoder().decode(readFileSync(new URL("../../../contracts/canonical-vectors.json", import.meta.url)))).vectors as Vector[];

test("cross-language vectors: same canonical output or same rejection (and location) as Python", () => {
  assert.ok(vectors.length >= 40);
  for (const v of vectors) {
    if (v.error) {
      let err: unknown = null;
      try {
        decodeCanonical(utf8(v.input));
      } catch (e) {
        err = e;
      }
      assert.ok(err instanceof CanonicalError, `${v.name}: expected a rejection`);
      assert.equal((err as CanonicalError).location, v.location, `${v.name}: location`);
    } else {
      assert.equal(encodeCanonical(decodeCanonical(utf8(v.input))), v.canonical, v.name);
    }
  }
});

test("keys sort by code point, not UTF-16 unit", () => {
  assert.equal(compareCodePoints("\uff5e", "\u{1F600}"), -1);
  assert.equal(encodeCanonical({ "\u{1F600}": 1, "\uff5e": 2 }), '{"\uff5e":2,"\u{1F600}":1}');
});

test("encoder rejects floats, big integers, lone surrogates and unsupported types", () => {
  for (const bad of [1.5, 2 ** 53, -(2 ** 53), "\ud800", { a: [1, 0.1] }, undefined, () => 1]) {
    assert.throws(() => encodeCanonical(bad), CanonicalError);
  }
  assert.equal(encodeCanonical(-0), "0");
});

test("decoder rejects a byte order mark and invalid UTF-8", () => {
  assert.throws(() => decodeCanonical(new Uint8Array([0xef, 0xbb, 0xbf, 0x7b, 0x7d])), CanonicalError);
  assert.throws(() => decodeCanonical(new Uint8Array([0x22, 0xff, 0x22])), CanonicalError);
});

test("duplicate keys are rejected even when one key is escaped, and __proto__ is just a key", () => {
  assert.throws(() => decodeCanonicalText('{"a":1,"\\u0061":2}'), CanonicalError);
  const v = decodeCanonicalText('{"__proto__":1}') as Record<string, unknown>;
  assert.equal(Object.keys(v).length, 1);
  assert.equal(({} as Record<string, unknown>)["polluted"], undefined);
});

test("round trip is a fixed point on canonical text", () => {
  const t = encodeCanonical({ z: [1, { y: null, x: "é\n" }], a: true });
  assert.equal(encodeCanonical(decodeCanonicalText(t)), t);
});
