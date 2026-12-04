"""Canonical_JSON: one deterministic byte encoding (Requirements 11.1, 11.11).

Contract is published in docs/canonical-json.md. Standard library only.
"""

from __future__ import annotations

import json
from typing import Any

MAX_SAFE_INT = 2**53 - 1


class CanonicalError(ValueError):
    """Encoding or decoding failure. ``location`` is a JSON pointer ('' = document root)."""

    def __init__(self, location: str, reason: str) -> None:
        super().__init__(f"{location or '<root>'}: {reason}")
        self.location = location
        self.reason = reason


def _ptr(parent: str, key: Any) -> str:
    return parent + "/" + str(key).replace("~", "~0").replace("/", "~1")


_SHORT = {'"': '\\"', "\\": "\\\\", "\n": "\\n", "\r": "\\r", "\t": "\\t", "\b": "\\b", "\f": "\\f"}


def _has_surrogate(s: str) -> bool:
    return any(0xD800 <= ord(c) <= 0xDFFF for c in s)


def _enc_str(s: str, loc: str) -> str:
    if _has_surrogate(s):
        raise CanonicalError(loc, "lone surrogate in string")
    out = ['"']
    for ch in s:
        if ch in _SHORT:
            out.append(_SHORT[ch])
        elif ord(ch) < 0x20:
            out.append("\\u%04x" % ord(ch))
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def _enc(value: Any, loc: str, parts: list[str]) -> None:
    if value is None:
        parts.append("null")
    elif value is True:
        parts.append("true")
    elif value is False:
        parts.append("false")
    elif isinstance(value, int):
        if abs(value) > MAX_SAFE_INT:
            raise CanonicalError(loc, "integer outside +/-(2^53-1)")
        parts.append(str(int(value)))
    elif isinstance(value, float):
        raise CanonicalError(loc, "floats are not allowed")
    elif isinstance(value, str):
        parts.append(_enc_str(value, loc))
    elif isinstance(value, (list, tuple)):
        parts.append("[")
        for i, item in enumerate(value):
            if i:
                parts.append(",")
            _enc(item, _ptr(loc, i), parts)
        parts.append("]")
    elif isinstance(value, dict):
        for k in value:
            if not isinstance(k, str):
                raise CanonicalError(loc, "object key is not a string")
        parts.append("{")
        for i, k in enumerate(sorted(value)):  # str order is by code point
            if i:
                parts.append(",")
            parts.append(_enc_str(k, _ptr(loc, k)))
            parts.append(":")
            _enc(value[k], _ptr(loc, k), parts)
        parts.append("}")
    else:
        raise CanonicalError(loc, f"unsupported type {type(value).__name__}")


def encode(value: Any) -> bytes:
    """Encode to Canonical_JSON bytes (UTF-8, no BOM, no whitespace, sorted keys)."""
    parts: list[str] = []
    _enc(value, "", parts)
    return "".join(parts).encode("utf-8")


class _Pairs(list):
    """Raw ordered pairs of one JSON object, resolved to a dict by the location-aware walk."""


class _Bad:
    def __init__(self, text: str) -> None:
        self.text = text


def _build(node: Any, loc: str) -> Any:
    if isinstance(node, _Pairs):
        out: dict[str, Any] = {}
        for k, v in node:
            kl = _ptr(loc, k)
            if _has_surrogate(k):
                raise CanonicalError(kl, "lone surrogate in object key")
            if k in out:
                raise CanonicalError(kl, "duplicate object key")
            out[k] = _build(v, kl)
        return out
    if isinstance(node, list):
        return [_build(v, _ptr(loc, i)) for i, v in enumerate(node)]
    if isinstance(node, _Bad):
        raise CanonicalError(loc, f"non-integer number {node.text!r} is not allowed")
    if isinstance(node, bool) or node is None:
        return node
    if isinstance(node, int):
        if abs(node) > MAX_SAFE_INT:
            raise CanonicalError(loc, "integer outside +/-(2^53-1)")
        return node
    if isinstance(node, str):
        if _has_surrogate(node):
            raise CanonicalError(loc, "lone surrogate in string")
        return node
    raise CanonicalError(loc, f"unsupported value {type(node).__name__}")


def decode(data: bytes) -> Any:
    """Strictly decode JSON bytes. Rejects BOM, invalid UTF-8, duplicate keys, floats,
    lone surrogates and out-of-range integers, naming the location."""
    if not isinstance(data, (bytes, bytearray)):
        raise CanonicalError("", "input must be bytes")
    if data.startswith(b"\xef\xbb\xbf"):
        raise CanonicalError("", "byte order mark is not allowed")
    try:
        text = bytes(data).decode("utf-8")
    except UnicodeDecodeError as exc:
        raise CanonicalError("", f"invalid UTF-8 at byte {exc.start}") from None
    try:
        raw = json.loads(
            text,
            object_pairs_hook=_Pairs,
            parse_float=_Bad,
            parse_constant=_Bad,
        )
    except json.JSONDecodeError as exc:
        raise CanonicalError("", f"malformed JSON at line {exc.lineno} column {exc.colno}: {exc.msg}") from None
    except RecursionError:
        raise CanonicalError("", "nesting too deep") from None
    return _build(raw, "")
