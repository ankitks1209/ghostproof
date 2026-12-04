"""Tasks 3.3, 3.4, 3.5: manifest parser and printer (Requirements 3.1 to 3.7, 6.1)."""

from __future__ import annotations

import copy
import json

import pytest
from hypothesis import given, strategies as st

from ghostproof.engine.manifest import (
    ControlledChallenge, Manifest, ManifestError, Requirement, ScenarioDecl, SourceModification,
    SymbolAssociation, manifest_to_dict, parse_manifest, print_manifest,
)

D = "0" * 64
GOOD = {
    "manifest_version": 1, "fixture_id": "payment_retry", "title": "Payment retry policy",
    "description": "Synthetic.",
    "requirements": [{"id": "PAY-003", "text": "Retry only transient failures."}],
    "production_files": ["payment/retry.py"],
    "symbol_associations": [{"requirement_id": "PAY-003", "symbols": ["payment/retry.py::RetryPolicy.should_retry"]}],
    "scenarios": {"weak": {"test_files": ["tests_weak/test_retry.py"]},
                  "improved": {"test_files": ["tests_improved/test_retry.py"]}},
    "controlled_challenges": [{"id": "CC-1", "requirement_id": "PAY-003", "description": "d",
                               "modification": {"file": "payment/retry.py", "find": "a", "replace": "b"}}],
    "allowed_files": ["ghostproof-fixture.json", "payment/retry.py", "tests_improved/test_retry.py",
                      "tests_weak/test_retry.py"],
    "file_digests": {"payment/retry.py": D, "tests_improved/test_retry.py": D, "tests_weak/test_retry.py": D},
}


def dump(d) -> bytes:
    return json.dumps(d).encode()


def test_design_example_parses_prints_and_parses_back():
    m = parse_manifest(dump(GOOD))
    assert m.fixture_id == "payment_retry" and m.scenarios[0].name == "weak"
    assert parse_manifest(print_manifest(m)) == m
    assert manifest_to_dict(m) == GOOD


# --- Property 5 -------------------------------------------------------------------
_ident = st.from_regex(r"[a-z][a-z0-9_]{0,6}", fullmatch=True)
_text = st.text(st.characters(blacklist_categories=("Cs",)), min_size=1, max_size=10)
_rid = st.from_regex(r"[A-Z]{2,4}-[0-9]{1,3}", fullmatch=True)
_hex = st.from_regex(r"[0-9a-f]{64}", fullmatch=True)


@st.composite
def manifests(draw):
    rids = draw(st.lists(_rid, min_size=1, max_size=3, unique=True))
    prod = draw(st.lists(_ident.map(lambda s: f"p/{s}.py"), min_size=1, max_size=3, unique=True))
    weak = draw(st.lists(_ident.map(lambda s: f"w/test_{s}.py"), min_size=1, max_size=2, unique=True))
    imp = draw(st.lists(_ident.map(lambda s: f"i/test_{s}.py"), min_size=1, max_size=2, unique=True))
    assocs = tuple(
        SymbolAssociation(r, tuple(f"{draw(st.sampled_from(prod))}::{q}" for q in
                                   draw(st.lists(_ident, min_size=1, max_size=2, unique=True))))
        for r in draw(st.lists(st.sampled_from(rids), max_size=3)))
    assocs = tuple(SymbolAssociation(a.requirement_id, tuple(dict.fromkeys(a.symbols))) for a in assocs)
    find = draw(_text)
    repl = draw(st.text(max_size=8).filter(lambda x: x != find))
    files = ["ghostproof-fixture.json", *prod, *weak, *imp]
    return Manifest(
        1, draw(st.from_regex(r"[a-z][a-z0-9_-]{1,10}", fullmatch=True)), draw(_text), draw(_text),
        tuple(Requirement(r, draw(_text)) for r in rids), tuple(prod), assocs, tuple(files),
        {f: draw(_hex) for f in files[1:]},
        (ScenarioDecl("weak", tuple(weak)), ScenarioDecl("improved", tuple(imp))),
        (ControlledChallenge("CC-1", draw(st.sampled_from(rids)), draw(_text),
                             SourceModification(draw(st.sampled_from(prod)), find, repl)),),
    )


@given(manifests())
def test_property5_manifest_round_trip(m):
    assert parse_manifest(print_manifest(m)) == m


# --- Property 6: strict parsing ----------------------------------------------------
def mutate(fn):
    d = copy.deepcopy(GOOD)
    fn(d)
    return d


CASES = [
    ("missing top field", mutate(lambda d: d.pop("title")), "/title", "missing"),
    ("unknown top field", mutate(lambda d: d.update(extra=1)), "/extra", "unknown"),
    ("unknown nested field", mutate(lambda d: d["requirements"][0].update(x=1)), "/requirements/0/x", "unknown"),
    ("missing nested field", mutate(lambda d: d["controlled_challenges"][0]["modification"].pop("find")),
     "/controlled_challenges/0/modification/find", "missing"),
    ("bad version", mutate(lambda d: d.update(manifest_version=2)), "/manifest_version", "unsupported"),
    ("bool version", mutate(lambda d: d.update(manifest_version=True)), "/manifest_version", "unsupported"),
    ("bad fixture id", mutate(lambda d: d.update(fixture_id="Bad ID")), "/fixture_id", "pattern"),
    ("empty title", mutate(lambda d: d.update(title="")), "/title", "non-empty"),
    ("non-string title", mutate(lambda d: d.update(title=3)), "/title", "non-empty"),
    ("bad requirement id", mutate(lambda d: d["requirements"][0].update(id="pay-3")), "/requirements/0/id", "pattern"),
    ("duplicate requirement", mutate(lambda d: d["requirements"].append(dict(d["requirements"][0]))),
     "/requirements/1/id", "duplicate requirement identifier 'PAY-003'"),
    ("empty requirements", mutate(lambda d: d.update(requirements=[])), "/requirements", "non-empty"),
    ("undeclared assoc requirement", mutate(lambda d: d["symbol_associations"][0].update(requirement_id="ZZ-1")),
     "/symbol_associations/0/requirement_id", "undeclared requirement identifier 'ZZ-1'"),
    ("undeclared challenge requirement", mutate(lambda d: d["controlled_challenges"][0].update(requirement_id="ZZ-1")),
     "/controlled_challenges/0/requirement_id", "undeclared requirement identifier 'ZZ-1'"),
    ("duplicate symbol", mutate(lambda d: d["symbol_associations"][0]["symbols"].append("payment/retry.py::RetryPolicy.should_retry")),
     "/symbol_associations/0/symbols/1", "duplicate"),
    ("bad symbol shape", mutate(lambda d: d["symbol_associations"][0].update(symbols=["payment/retry.py"])),
     "/symbol_associations/0/symbols/0", "symbol must be"),
    ("symbol outside production", mutate(lambda d: d["symbol_associations"][0].update(symbols=["other.py::f"])),
     "/symbol_associations/0/symbols/0", "not in production_files"),
    ("symbol bad qualname", mutate(lambda d: d["symbol_associations"][0].update(symbols=["payment/retry.py::a..b"])),
     "/symbol_associations/0/symbols/0", "dotted identifier"),
    ("duplicate production file", mutate(lambda d: d["production_files"].append("payment/retry.py")),
     "/production_files/1", "duplicate"),
    ("duplicate allowed file", mutate(lambda d: d["allowed_files"].append("payment/retry.py")),
     "/allowed_files/4", "duplicate"),
    ("duplicate test file", mutate(lambda d: d["scenarios"]["weak"]["test_files"].append("tests_weak/test_retry.py")),
     "/scenarios/weak/test_files/1", "duplicate"),
    ("missing scenario", mutate(lambda d: d["scenarios"].pop("improved")), "/scenarios/improved", "missing required scenario"),
    ("extra scenario", mutate(lambda d: d["scenarios"].update(strong={"test_files": ["x"]})),
     "/scenarios/strong", "unknown scenario"),
    ("empty test files", mutate(lambda d: d["scenarios"]["weak"].update(test_files=[])),
     "/scenarios/weak/test_files", "must not be empty"),
    ("zero challenges", mutate(lambda d: d.update(controlled_challenges=[])), "/controlled_challenges", "exactly one"),
    ("two challenges", mutate(lambda d: d["controlled_challenges"].append(dict(d["controlled_challenges"][0]))),
     "/controlled_challenges", "exactly one"),
    ("challenge file outside production", mutate(lambda d: d["controlled_challenges"][0]["modification"].update(file="x.py")),
     "/controlled_challenges/0/modification/file", "not in production_files"),
    ("challenge no-op", mutate(lambda d: d["controlled_challenges"][0]["modification"].update(replace="a")),
     "/controlled_challenges/0/modification/replace", "equals the original"),
    ("bad digest", mutate(lambda d: d["file_digests"].update({"payment/retry.py": "ABC"})),
     "/file_digests/payment~1retry.py", "64 lowercase hex"),
    ("uppercase digest", mutate(lambda d: d["file_digests"].update({"payment/retry.py": "A" * 64})),
     "/file_digests/payment~1retry.py", "64 lowercase hex"),
    ("self-referential digest", mutate(lambda d: d["file_digests"].update({"ghostproof-fixture.json": D})),
     "/file_digests/ghostproof-fixture.json", "self-referential manifest digest"),
]


@pytest.mark.parametrize("name,doc,loc,why", CASES, ids=[c[0] for c in CASES])
def test_property6_strict_parsing_names_location_and_reason(name, doc, loc, why):
    with pytest.raises(ManifestError) as e:
        parse_manifest(dump(doc))
    assert e.value.location == loc and why in e.value.reason


@pytest.mark.parametrize("raw,loc,why", [
    (b'{"a":1,"a":2}', "/a", "duplicate"),
    (b'{', "", "malformed"),
    (b'[]', "", "expected an object"),
    (b'\xef\xbb\xbf{}', "", "byte order"),
    (b'{"manifest_version": 1.0}', "/manifest_version", "non-integer"),
])
def test_malformed_documents(raw, loc, why):
    with pytest.raises(ManifestError) as e:
        parse_manifest(raw)
    assert e.value.location == loc and why in e.value.reason


def test_nested_duplicate_key_is_rejected():
    raw = dump(GOOD).replace(b'"text": "Retry only transient failures."',
                             b'"text": "x", "text": "y"')
    with pytest.raises(ManifestError, match="duplicate"):
        parse_manifest(raw)

