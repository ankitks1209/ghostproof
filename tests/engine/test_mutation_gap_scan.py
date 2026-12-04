"""Targeted verification of operator-gap scanning (approved deviation from tokenize-based location).

Covers comments that contain operator text, multiline expressions, Unicode byte offsets, and
line-ending preservation for every supported operator."""

from __future__ import annotations

import ast

import pytest

from ghostproof.engine.mutation import (
    FAMILY_COMPARISON, FAMILY_CONNECTOR, AssociatedSymbol, _Source, generate_for_file,
)

OPS = [("==", "!="), ("!=", "=="), ("<", "<="), ("<=", "<"), (">", ">="), (">=", ">")]


def gen(src: bytes):
    return generate_for_file("p.py", src, [AssociatedSymbol("p.py", "f", ("R-1",))], "d" * 64)


@pytest.mark.parametrize("eol", [b"\n", b"\r\n", b"\r"])
@pytest.mark.parametrize("op,swap", OPS)
def test_every_operator_with_comments_containing_operator_text(op, swap, eol):
    o = op.encode()
    src = (b"def f(a, b):" + eol +
           b"    return (a  # a < b == c and d or e" + eol +
           b"            " + o + b"  # " + o + b" is in not" + eol +
           b"            b)" + eol)
    ms, ds = gen(src)
    cmp = [m for m in ms if m.family == FAMILY_COMPARISON]
    assert ds == [] and len(cmp) == 1
    out = cmp[0].mutated_bytes(src)
    assert out == src.replace(b"            " + o + b"  #", b"            " + swap.encode() + b"  #", 1)
    assert out.count(eol) == src.count(eol)
    ast.parse(out)
    assert src[cmp[0].splice.start:cmp[0].splice.end] == o


@pytest.mark.parametrize("eol", [b"\n", b"\r\n", b"\r"])
def test_connectors_with_comments_containing_keywords(eol):
    src = (b"def f(a, b, c):" + eol +
           b"    return (a  # and or not" + eol +
           b"            and  # or and" + eol +
           b"            b or c)" + eol)
    ms, _ = gen(src)
    conn = [m for m in ms if m.family == FAMILY_CONNECTOR]
    assert conn  # nested BoolOp and outer BoolOp are separate locations
    for m in conn:
        out = m.mutated_bytes(src)
        assert b"# and or not" in out and b"# or and" in out
        assert out.count(eol) == src.count(eol)
        ast.parse(out)


@pytest.mark.parametrize("op,swap", OPS)
def test_unicode_before_operator_on_continued_line(op, swap):
    # multi-byte characters sit before the operator on the same physical line, inside a multiline expression
    src = f"def f(a, b):\n    return ('é€😀' + a,\n            'ñ' {op} b)\n".encode()
    ms, ds = gen(src)
    cmp = [m for m in ms if m.family == FAMILY_COMPARISON]
    assert ds == [] and len(cmp) == 1
    m = cmp[0]
    line = src.split(b"\n")[2]
    assert m.location.start_line == 3 and m.location.start_col_byte == line.index(op.encode())
    assert m.mutated_bytes(src) == src.replace(f"'ñ' {op} b".encode(), f"'ñ' {swap} b".encode())
    s = _Source(src)
    assert s.abs(m.location.start_line, m.location.start_col_byte) == m.splice.start


def test_backslash_continuation_between_operand_and_operator():
    src = b"def f(a, b):\n    return a \\\n        < \\\n        b\n"
    ms, ds = gen(src)
    (m,) = [m for m in ms if m.family == FAMILY_COMPARISON]
    assert ds == [] and m.mutated_bytes(src) == src.replace(b"< \\", b"<= \\")


def test_parenthesized_operands_and_operator_lookalikes_in_strings():
    src = b"def f(a, b):\n    return (a) < (b) and 'x <= y' != \"a == b\"\n"
    ms, ds = gen(src)
    cmp = sorted((m for m in ms if m.family == FAMILY_COMPARISON), key=lambda m: m.splice.start)
    assert ds == [] and [src[m.splice.start:m.splice.end] for m in cmp] == [b"<", b"!="]
    for m in cmp:
        ast.parse(m.mutated_bytes(src))


def test_ineligible_operator_gaps_produce_no_mutant_and_no_discard():
    src = b"def f(a, b):\n    return a is not b, a not in b, a  # <\n"
    ms, ds = gen(src)
    assert [m for m in ms if m.family == FAMILY_COMPARISON] == [] and ds == []
