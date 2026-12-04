# Canonical_JSON contract

Used for manifests' digests of record, Mutant_IDs, the Evidence_Hash and Reports (Requirements 11.1, 11.11). Implemented in `ghostproof/engine/canonical.py`. Self-defined, no RFC 8785 dependency.

## Encoding

- UTF-8, no byte order mark, no trailing newline.
- Object keys are unique and sorted by Unicode code point. No whitespace: separators are `,` and `:`.
- Strings: escape only `"` (`\"`), `\` (`\\`) and U+0000 to U+001F. Use the short forms `\n \r \t \b \f`; other control characters use `\u00xx` with lowercase hex. Every other character, including non-ASCII and astral characters, is written literally as UTF-8. `/` is not escaped. DEL (U+007F) is literal.
- Numbers: integers only, written in decimal with no leading zeros, no `+`, no exponent. Allowed range is -(2^53 - 1) to 2^53 - 1. `true`, `false` and `null` are allowed. Floats are never written. A ratio is stored as `{"killed": k, "conclusive": n}` or the string `"N/A"`.
- Lists keep the order documented for each field: node IDs lexicographic, the Planned_Mutant_Inventory by the mutation ordering key, `files` and digests by sorted key where they are objects.

## Strict decoding

Input must be bytes. Decoding rejects, naming the JSON-pointer location (`/` + path, `~0` for `~`, `~1` for `/`):

- a byte order mark or invalid UTF-8,
- malformed JSON,
- duplicate object keys,
- lone surrogates in strings or keys (for example `"\ud800"`),
- any float, exponent form, `NaN` or `Infinity`,
- integers outside +/-(2^53 - 1).

`decode(encode(x)) == x` for every accepted value, and `encode(decode(b)) == b` for any `b` that is already canonical.
