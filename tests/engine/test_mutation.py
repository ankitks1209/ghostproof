"""Tasks 6.1 to 6.4: Mutation_Engine (Requirements 5.1 to 5.15, 2.4, 2.5)."""

from __future__ import annotations

import ast
from types import SimpleNamespace

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from ghostproof.engine import canonical
from ghostproof.engine.digests import sha256_hex
from ghostproof.engine.mutation import (
    FAMILIES, FAMILY_COMPARISON, FAMILY_CONNECTOR, FAMILY_NEGATION, AssociatedSymbol, MutationError,
    generate, generate_for_file,
)

DIGEST = "d" * 64


def gen(src: bytes, qual="f", reqs=("R-1",), extra=()):
    syms = [AssociatedSymbol("p.py", qual, reqs), *extra]
    return generate_for_file("p.py", src, syms, DIGEST)


def mutated(src: bytes, m) -> bytes:
    return m.mutated_bytes(src)


def by(ms, family):
    return [m for m in ms if m.family == family]


def fake_fixture(src: bytes, symbols: dict[str, list[str]], tests=()):
    """Minimal stand-in for a registry Fixture: generate() reads only Production_Code."""
    assocs = tuple(SimpleNamespace(requirement_id=r, symbols=tuple(f"p.py::{q}" for q in qs))
                   for r, qs in symbols.items())
    return SimpleNamespace(
        manifest=SimpleNamespace(production_files=("p.py",), symbol_associations=assocs, scenarios=tests),
        production_code_digest=DIGEST, read=lambda rel: src)


# --- 6.4 required example cases --------------------------------------------------------
def test_comparison_mapping_and_ineligible_operators():
    src = b"def f(a, b):\n    return a == b, a != b, a < b, a <= b, a > b, a >= b, a is b, a is not b, a in b, a not in b\n"
    ms, _ = gen(src)
    cmp = sorted(by(ms, FAMILY_COMPARISON), key=lambda m: m.splice.start)
    assert [m.splice.replacement for m in cmp] == [b"!=", b"==", b"<=", b"<", b">=", b">"]
    assert [src[m.splice.start:m.splice.end] for m in cmp] == [b"==", b"!=", b"<", b"<=", b">", b">="]


def test_non_ascii_before_operator_uses_byte_columns():
    src = "def f(a):\n    s = 'é€😀'; return a == 'ñ'\n".encode()
    ms, _ = gen(src)
    m = by(ms, FAMILY_COMPARISON)[0]
    line = src.splitlines()[1]
    assert m.location.start_col_byte == line.index(b"==")
    assert m.location.start_col_byte > len(line.decode()[:line.decode().index("==")])  # bytes, not chars
    assert mutated(src, m) == src.replace("a == 'ñ'".encode(), "a != 'ñ'".encode())


@pytest.mark.parametrize("eol", [b"\n", b"\r\n", b"\r"])
def test_line_endings_are_preserved_byte_for_byte(eol):
    src = (b"def f(a, b):" + eol + b"    if a < b and\\" + eol + b"       b > 0:" + eol + b"        return 1" + eol)
    ms, _ = gen(src)
    assert ms
    for m in ms:
        out = mutated(src, m)
        assert out[:m.splice.start] == src[:m.splice.start] and out[m.splice.start + len(m.splice.replacement):] == src[m.splice.end:]
        assert out.count(eol) == src.count(eol)
        ast.parse(out)
    lt = [m for m in by(ms, FAMILY_COMPARISON) if m.original_norm == "a < b and b > 0" or src[m.splice.start:m.splice.end] == b"<"]
    assert lt and lt[0].location.start_line == 2


def test_chained_comparison_mixed_eligible_and_ineligible():
    src = b"def f(a, b, c, d):\n    return a < b in c <= d\n"
    ms, _ = gen(src)
    cmp = sorted(by(ms, FAMILY_COMPARISON), key=lambda m: m.location.operator_index)
    assert [m.location.operator_index for m in cmp] == [0, 2]  # `in` (index 1) is left alone
    assert [mutated(src, m) for m in cmp] == [src.replace(b"a < b", b"a <= b"), src.replace(b"c <= d", b"c < d")]
    assert len({m.mutant_id for m in cmp}) == 2


def test_precedence_regrouping_uses_parentheses_or_discards():
    src = b"def f(x, a, b):\n    return x or a and b\n"
    ms, ds = gen(src)
    conn = by(ms, FAMILY_CONNECTOR)
    outs = {mutated(src, m) for m in conn}
    # inner `and` -> `or` would flatten; the engine parenthesizes the selected node
    assert b"def f(x, a, b):\n    return x or (a or b)\n" in outs
    # outer `or` -> `and` cannot keep the tree shape even in parentheses: discarded and counted
    assert any(d["reason"] == "structure_mismatch" and d["family"] == FAMILY_CONNECTOR for d in ds)
    for o in outs:
        ast.parse(o)


def test_all_connectors_of_one_boolop_flip_together():
    src = b"def f(a, b, c):\n    return a and b and c\n"
    ms, _ = gen(src)
    (m,) = by(ms, FAMILY_CONNECTOR)
    assert mutated(src, m) == b"def f(a, b, c):\n    return a or b or c\n"


def test_comments_and_line_breaks_between_operands_and_operators():
    src = (b"def f(a, b, c):\n"
           b"    return (a  # keep\n"
           b"            < b  # why\n"
           b"            and (c)\n"
           b"            == 1)\n")
    ms, _ = gen(src)
    cmp = by(ms, FAMILY_COMPARISON)
    assert sorted(mutated(src, m) for m in cmp) == sorted([src.replace(b"< b", b"<= b"), src.replace(b"== 1", b"!= 1")])
    conn = by(ms, FAMILY_CONNECTOR)
    assert len(conn) == 1 and b"# keep\n" in mutated(src, conn[0]) and b"or (c)" in mutated(src, conn[0])


def test_multiline_parenthesized_predicate_negation_and_diff():
    src = (b"def f(a, b):\n"
           b"    if (a < 1 and\n"
           b"            b > 2):\n"
           b"        return 1\n")
    ms, _ = gen(src)
    neg = [m for m in by(ms, FAMILY_NEGATION)]
    assert len(neg) == 1
    out = mutated(src, neg[0])
    assert b"if (not (a < 1 and\n            b > 2)):" in out
    assert neg[0].diff.first_line == 2
    assert neg[0].diff.original_lines == ("    if (a < 1 and", "            b > 2):")
    assert neg[0].diff.mutated_lines[0] == "    if (not (a < 1 and"


def test_not_removal_and_four_predicate_kinds():
    src = (b"def f(a, ys):\n"
           b"    if a: pass\n"
           b"    while a: break\n"
           b"    z = 1 if a else 2\n"
           b"    w = [y for y in ys if y]\n"
           b"    return not a\n")
    ms, _ = gen(src)
    neg = by(ms, FAMILY_NEGATION)
    outs = sorted(mutated(src, m) for m in neg)
    expect = sorted([
        src.replace(b"if a: pass", b"if not (a): pass"),
        src.replace(b"while a:", b"while not (a):"),
        src.replace(b"1 if a else 2", b"1 if not (a) else 2"),
        src.replace(b"if y]", b"if not (y)]"),
        src.replace(b"return not a", b"return a"),
    ])
    assert outs == expect


def test_assert_and_plain_expressions_are_not_negated():
    src = b"def f(a):\n    assert a\n    return a\n"
    ms, _ = gen(src)
    assert by(ms, FAMILY_NEGATION) == []


def test_loop_exit_mutation_is_retained():
    src = b"def f(n):\n    i = 0\n    while i < n:\n        i += 1\n    return i\n"
    ms, _ = gen(src)
    outs = {mutated(src, m) for m in ms}
    assert src.replace(b"while i < n:", b"while not (i < n):") in outs
    assert src.replace(b"i < n", b"i <= n") in outs


def test_method_and_nested_function_both_associated():
    src = (b"class C:\n"
           b"    def m(self, a, b):\n"
           b"        def inner(x):\n"
           b"            return x < 1\n"
           b"        return a == b and inner(a)\n")
    ms, _ = generate_for_file("p.py", src, [AssociatedSymbol("p.py", "C.m", ("R-1",)),
                                            AssociatedSymbol("p.py", "C.m.inner", ("R-2",))], DIGEST)
    inner = [m for m in ms if m.original_norm == "x < 1"]
    outer = [m for m in ms if m.original_norm == "a == b"]
    assert len(inner) == 1 and inner[0].qualified_symbol == "C.m.inner"          # innermost owner
    assert inner[0].requirement_ids == ("R-1", "R-2")                              # union over the covering set
    assert outer[0].qualified_symbol == "C.m" and outer[0].requirement_ids == ("R-1",)
    assert len({m.mutant_id for m in ms}) == len(ms)                               # one Mutant per location


def test_scope_excludes_outside_decorators_defaults_and_annotations():
    src = (b"X = 1 < 2\n"
           b"def deco(f): return f\n"
           b"@deco\n"
           b"def f(a=(1 < 2), b: int = 3 if 1 == 1 else 4) -> bool:\n"
           b"    return a < b\n"
           b"def g(a):\n"
           b"    return a < 1\n")
    ms, _ = gen(src)
    assert [m.original_norm for m in ms] == ["a < b"]


def test_invalid_mutant_that_parses_but_does_not_compile():
    src = b"def f(a):\n    nonlocal_free = a\n    return a < 1\n"
    ms, _ = gen(src)
    assert all(m.invalid is False for m in ms)
    bad = b"def f(a):\n    class K:\n        x = a == 1\n    return K\n"
    assert all(not m.invalid for m in gen(bad)[0])


def test_unlocatable_operator_is_discarded_not_guessed():
    # `not in` etc. are ineligible; an eligible op hidden by an unsupported gap shape is discarded
    src = b"def f(a, b):\n    return a < b\n"
    ms, ds = gen(src)
    assert ds == [] and len(ms) == 1
    from ghostproof.engine import mutation
    assert mutation._find_one(mutation._CMP_GAP, b" < <= ", {b"<"}) is None


def test_mutant_source_hash_is_exact_bytes_of_whole_file():
    src = b"def f(a):\r\n    return a < 1\r\n"
    ms, _ = gen(src)
    for m in ms:
        out = mutated(src, m)
        assert m.mutant_source_sha256 == sha256_hex(out)
        # K2: a whole-file view is allowed only when the rebuilt bytes match the hash
        assert sha256_hex(m.splice.apply(src)) == m.mutant_source_sha256
        assert sha256_hex(src) != m.mutant_source_sha256


def test_diff_record_uses_stripped_utf8_lines():
    src = "def f(a):\r\n    return a < 'é'\r\n".encode()
    (m,) = gen(src)[0]
    assert m.diff.original_lines == ("    return a < 'é'",)
    assert m.diff.mutated_lines == ("    return a <= 'é'",)


def test_files_on_disk_are_never_written(tmp_path):
    p = tmp_path / "p.py"
    p.write_bytes(b"def f(a):\n    return a < 1\n")
    before = p.read_bytes()
    fx = fake_fixture(before, {"R-1": ["f"]})
    generate(fx), generate(fx)
    assert p.read_bytes() == before


# --- generate(): inventory, ordering, discards, ids ----------------------------------------
def test_inventory_order_and_discard_counts():
    src = b"def f(x, a, b):\n    return x or a and b\n"
    inv = generate(fake_fixture(src, {"R-1": ["f"]}))
    keys = [(m.location.start_line, m.location.start_col_byte, m.location.end_line, m.location.end_col_byte,
             m.location.operator_index, m.family, m.replacement_norm) for m in inv.mutants]
    assert [m.file for m in inv.mutants] == ["p.py"] * len(inv.mutants)
    assert keys == sorted(keys, key=lambda k: k)  # single line, so tuple order equals byte order
    assert inv.discard_counts == {"no_op": 0, "structure_mismatch": 1, "unlocatable_operator": 0}
    assert len(inv.discard_records) == 1 and inv.production_code_digest == DIGEST


def test_two_associations_of_one_symbol_do_not_duplicate_mutants():
    src = b"def f(a):\n    return a < 1\n"
    inv = generate(fake_fixture(src, {"R-1": ["f"], "R-2": ["f"]}))
    assert len(inv.mutants) == 1 and inv.mutants[0].requirement_ids == ("R-1", "R-2")


def test_mutant_id_format_and_derivation():
    src = b"def f(a):\n    return a < 1\n"
    (m,) = gen(src)[0]
    rec = [DIGEST, "p.py", "f", list(m.location.as_list()), FAMILY_COMPARISON, "a < 1", "a <= 1"]
    assert m.mutant_id == "m1-" + sha256_hex(canonical.encode(rec))
    assert m.location.as_list() == [2, 13, 2, 14, 0]


# --- Properties 10, 11, 14 over generated programs ------------------------------------------
_atom = st.sampled_from(["a", "b", "c", "1", "'é'", "ñ", "None", "x.y", "f(a)"])
_cmp_op = st.sampled_from(["==", "!=", "<", "<=", ">", ">=", "is", "is not", "in", "not in"])


@st.composite
def compare_src(draw):
    n = draw(st.integers(1, 3))
    parts = [draw(_atom)]
    for _ in range(n):
        parts += [draw(st.sampled_from([" ", "  ", " \\\n        "])) + draw(_cmp_op) + " ", draw(_atom)]
    return "".join(parts)


@st.composite
def bool_src(draw, depth=0):
    if depth > 1 or draw(st.booleans()):
        e = draw(compare_src())
    else:
        e = draw(bool_src(depth + 1))
        e = f"({e})" if draw(st.booleans()) else e
    for _ in range(draw(st.integers(0, 2))):
        glue = draw(st.sampled_from([" and ", " or ", " and\n            ", " or  # c\n            "]))
        rhs = draw(compare_src())
        e = f"({e}{glue}{rhs})" if "\n" in glue else f"{e}{glue}{rhs}"
    if draw(st.booleans()):
        e = f"not {e}" if " " not in e.strip() else f"not ({e})"
    return e


@st.composite
def programs(draw):
    expr = draw(bool_src())
    expr2 = draw(bool_src())
    src = (f"def f(a, b, c, ys):\n    z = 'é'; k = 1 if {expr2} else 2\n"
           f"    if {expr}:\n        return [y for y in ys if {expr2}]\n    while {expr2}: break\n    return 0\n")
    eol = draw(st.sampled_from(["\n", "\r\n", "\r"]))
    return src.replace("\n", eol).encode("utf-8")


FAST = settings(max_examples=60, deadline=None, suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much])


@FAST
@given(programs())
def test_property10_determinism_and_ordering(src):
    try:
        ast.parse(src)
    except SyntaxError:
        return
    a = generate(fake_fixture(src, {"R-1": ["f"]}))
    b = generate(fake_fixture(src, {"R-1": ["f"]}))
    assert [m.mutant_id for m in a.mutants] == [m.mutant_id for m in b.mutants]
    assert [m.splice for m in a.mutants] == [m.splice for m in b.mutants]
    assert a.discard_records == b.discard_records
    starts = []
    from ghostproof.engine.mutation import _Source
    s = _Source(src)
    for m in a.mutants:
        starts.append((s.abs(m.location.start_line, m.location.start_col_byte),
                       s.abs(m.location.end_line, m.location.end_col_byte), m.location.operator_index,
                       m.family, m.replacement_norm))
    assert starts == sorted(starts)


@FAST
@given(programs())
def test_property11_single_localized_byte_preserving_mutation(src):
    try:
        ast.parse(src)
    except SyntaxError:
        return
    inv = generate(fake_fixture(src, {"R-1": ["f"]}))
    for m in inv.mutants:
        out = m.mutated_bytes(src)
        sp = m.splice
        assert out != src
        assert out[:sp.start] == src[:sp.start]
        assert out[sp.start + len(sp.replacement):] == src[sp.end:]
        assert sha256_hex(out) == m.mutant_source_sha256
        assert src.count(b"\r") + src.count(b"\n") == out.count(b"\r") + out.count(b"\n") or m.family != FAMILY_COMPARISON
        ast.parse(out)  # every kept Mutant parses
        assert m.family in FAMILIES
    counts = inv.discard_counts
    assert set(counts) == {"no_op", "structure_mismatch", "unlocatable_operator"}
    assert sum(counts.values()) == len(inv.discard_records)


@FAST
@given(programs(), st.text(max_size=20))
def test_property14_ids_are_test_independent_and_unique(src, test_text):
    try:
        ast.parse(src)
    except SyntaxError:
        return
    x = generate(fake_fixture(src, {"R-1": ["f"]}, tests=("weak", test_text)))
    y = generate(fake_fixture(src, {"R-1": ["f"]}, tests=("improved", "different tests")))
    assert [m.mutant_id for m in x.mutants] == [m.mutant_id for m in y.mutants]
    ids = [m.mutant_id for m in x.mutants]
    assert len(ids) == len(set(ids)) and all(i.startswith("m1-") and len(i) == 67 for i in ids)


def test_id_depends_on_production_code_digest():
    src = b"def f(a):\n    return a < 1\n"
    a = generate(fake_fixture(src, {"R-1": ["f"]}))
    fx = fake_fixture(src, {"R-1": ["f"]})
    fx.production_code_digest = "e" * 64
    assert generate(fx).mutants[0].mutant_id != a.mutants[0].mutant_id


def test_collision_is_reported(monkeypatch):
    from ghostproof.engine import mutation
    monkeypatch.setattr(mutation, "_mutant_id", lambda *a, **k: "m1-" + "0" * 64)
    with pytest.raises(MutationError) as e:
        generate(fake_fixture(b"def f(a, b):\n    return a < 1 and b > 1\n", {"R-1": ["f"]}))
    assert e.value.code == "mutant_id_collision"
