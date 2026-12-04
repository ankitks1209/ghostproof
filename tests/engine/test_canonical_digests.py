"""Tasks 3.1, 3.2, 3.6: Canonical_JSON and digests (Requirements 1.3, 1.8, 2.5, 11.1, 11.11)."""

from __future__ import annotations

import hashlib

import pytest
from hypothesis import given, strategies as st

from ghostproof.engine import canonical, digests

# JSON values the encoder must round-trip.
_text = st.text(st.characters(blacklist_categories=("Cs",)), max_size=12)
_json = st.recursive(
    st.none() | st.booleans() | st.integers(-(2**53 - 1), 2**53 - 1) | _text,
    lambda c: st.lists(c, max_size=4) | st.dictionaries(_text, c, max_size=4),
    max_leaves=12,
)


@given(_json)
def test_roundtrip_and_canonical_fixed_point(value):
    data = canonical.encode(value)
    assert canonical.decode(data) == value
    assert canonical.encode(canonical.decode(data)) == data


def test_exact_bytes_sorted_keys_no_whitespace():
    assert canonical.encode({"b": [1, {"y": None, "x": True}], "a": "é"}) == \
        b'{"a":"\xc3\xa9","b":[1,{"x":true,"y":null}]}'


def test_keys_sorted_by_code_point_not_utf16():
    # By code point U+FF5E < U+1F600. By UTF-16 units the astral character would sort first.
    d = {"\U0001F600": 1, "\uff5e": 2}
    assert canonical.encode(d) == "{\"\uff5e\":2,\"\U0001F600\":1}".encode()


def test_string_escaping_rules():
    s = 'q"\\ \n\r\t\b\f\x00\x1f\x7f/é\U0001F600'
    assert canonical.encode(s) == (b'"q\\"\\\\ \\n\\r\\t\\b\\f\\u0000\\u001f\x7f/'
                                   b'\xc3\xa9\xf0\x9f\x98\x80"')
    assert canonical.decode(canonical.encode(s)) == s


@pytest.mark.parametrize("value,where", [
    (1.5, ""), ({"a": [1, 2.0]}, "/a/1"), (2**53, ""), (-(2**53), ""),
    ("\ud800", ""), ({"k\udc00": 1}, "/k\udc00"), ({1: 2}, ""), (object(), ""), ({"a": {1, 2}}, "/a"),
])
def test_encode_rejections_name_location(value, where):
    with pytest.raises(canonical.CanonicalError) as e:
        canonical.encode(value)
    assert e.value.location == where


def test_integer_bounds_accepted():
    for n in (0, -1, 2**53 - 1, -(2**53 - 1)):
        assert canonical.decode(canonical.encode(n)) == n


@pytest.mark.parametrize("data,loc,why", [
    (b'{"a":1,"a":2}', "/a", "duplicate"),
    (b'{"x":{"a":1,"b":2,"a":3}}', "/x/a", "duplicate"),
    (b'{"a":1.0}', "/a", "non-integer"),
    (b'[1,2e3]', "/1", "non-integer"),
    (b'[NaN]', "/0", "non-integer"),
    (b'[Infinity]', "/0", "non-integer"),
    (b'{"a":9007199254740992}', "/a", "outside"),
    (b'{"a":"\\ud800"}', "/a", "surrogate"),
    (b'{"\\udc00":1}', "/\udc00", "surrogate"),
    (b'\xef\xbb\xbf{}', "", "byte order mark"),
    (b'{"a":"\xff"}', "", "invalid UTF-8"),
    (b'{"a":', "", "malformed"),
    (b'{"a/b~":{"a/b~":1,"a/b~":2}}', "/a~1b~0/a~1b~0", "duplicate"),
])
def test_decode_rejections_name_location(data, loc, why):
    with pytest.raises(canonical.CanonicalError) as e:
        canonical.decode(data)
    assert e.value.location == loc and why in e.value.reason


def test_decode_requires_bytes():
    with pytest.raises(canonical.CanonicalError):
        canonical.decode("{}")  # type: ignore[arg-type]


def test_astral_and_control_characters_roundtrip():
    v = {"\U0001F600": "\x00\x1f\U0001F680 e\u0301"}
    assert canonical.decode(canonical.encode(v)) == v


# --- digests ----------------------------------------------------------------------
def test_file_and_manifest_digest_match_hashlib():
    data = b"line1\r\nline2\n"
    assert digests.file_digest(data) == hashlib.sha256(data).hexdigest()
    assert digests.manifest_digest(data) == hashlib.sha256(data).hexdigest()


def test_production_code_digest_by_hand_and_order_independent():
    a, b = "a" * 64, "b" * 64
    expect = hashlib.sha256(f"pkg/a.py\n{a}\npkg/b.py\n{b}\n".encode()).hexdigest()
    assert digests.production_code_digest({"pkg/a.py": a, "pkg/b.py": b}) == expect
    assert digests.production_code_digest({"pkg/b.py": b, "pkg/a.py": a}) == expect


def test_production_code_digest_changes_with_path_or_content():
    base = digests.production_code_digest({"a.py": "1" * 64})
    assert digests.production_code_digest({"b.py": "1" * 64}) != base
    assert digests.production_code_digest({"a.py": "2" * 64}) != base
    assert digests.production_code_digest({}) == hashlib.sha256(b"").hexdigest()
