"""Mutation_Engine: deterministic, byte-preserving AST mutation (Requirements 5.1 to 5.15, 2.4, 2.5).

Three families only: Comparison_Replacement, Boolean_Connector_Replacement, Boolean_Negation.
Production_Code is read as raw bytes and never re-encoded. A Mutant replaces exactly one byte
range ``[start, end)`` of the original file; every other byte, including line terminators,
indentation and comments, is copied unchanged. Nothing is regenerated with ``ast.unparse``.

Location (used for ordering and Mutant_ID): for Comparison_Replacement the operator token span;
for every other family the span of the mutated node (BoolOp, predicate, or ``not`` UnaryOp).
Columns are UTF-8 byte offsets within the line, exactly as ``ast`` reports them.

Operator and connector tokens are located by scanning the small gap between sibling operands
(whitespace, parentheses, comments and continuations only), which works for LF, CRLF and CR
files alike. Exactly one operator must be found, else the location is discarded as
``unlocatable_operator``.
"""

from __future__ import annotations

import ast
import copy
import re
import warnings
from dataclasses import dataclass, field
from typing import Any

from ghostproof.engine import canonical
from ghostproof.engine.digests import sha256_hex

FAMILY_COMPARISON = "Comparison_Replacement"
FAMILY_CONNECTOR = "Boolean_Connector_Replacement"
FAMILY_NEGATION = "Boolean_Negation"
FAMILIES = (FAMILY_COMPARISON, FAMILY_CONNECTOR, FAMILY_NEGATION)

# Fixed mapping (5.11). `is`, `is not`, `in`, `not in` are never mutated.
COMPARISON_TEXT = {ast.Eq: b"==", ast.NotEq: b"!=", ast.Lt: b"<", ast.LtE: b"<=", ast.Gt: b">", ast.GtE: b">="}
COMPARISON_SWAP = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt}

_CMP_GAP = re.compile(rb"#[^\r\n]*|==|!=|<=|>=|<|>|\bnot[ \t]+in\b|\bis[ \t]+not\b|\bis\b|\bin\b")
_BOOL_GAP = re.compile(rb"#[^\r\n]*|\band\b|\bor\b")

DISCARD_REASONS = ("no_op", "structure_mismatch", "unlocatable_operator")


class MutationError(Exception):
    """Run-failing mutation error with a stable ``code`` (for example ``mutant_id_collision``)."""

    def __init__(self, code: str, detail: Any = None) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


@dataclass(frozen=True)
class Location:
    start_line: int
    start_col_byte: int
    end_line: int
    end_col_byte: int
    operator_index: int

    def as_list(self) -> list[int]:
        return [self.start_line, self.start_col_byte, self.end_line, self.end_col_byte, self.operator_index]


@dataclass(frozen=True)
class SourceDiff:
    first_line: int
    original_lines: tuple[str, ...]
    mutated_lines: tuple[str, ...]


@dataclass(frozen=True)
class Splice:
    start: int
    end: int
    replacement: bytes

    def apply(self, data: bytes) -> bytes:
        return data[: self.start] + self.replacement + data[self.end:]


@dataclass(frozen=True)
class Mutant:
    mutant_id: str
    file: str
    qualified_symbol: str
    location: Location
    family: str
    original_norm: str
    replacement_norm: str
    requirement_ids: tuple[str, ...]
    mutant_source_sha256: str      # SHA-256 of the exact bytes of the complete mutated file (K2)
    diff: SourceDiff
    splice: Splice
    invalid: bool = False          # parses but fails compile(): classified INVALID_MUTANT (5.7)

    def mutated_bytes(self, original: bytes) -> bytes:
        return self.splice.apply(original)


@dataclass(frozen=True)
class Inventory:
    production_code_digest: str
    mutants: tuple[Mutant, ...]
    discard_counts: dict[str, int]
    discard_records: tuple[dict, ...]

    def by_id(self) -> dict[str, Mutant]:
        return {m.mutant_id: m for m in self.mutants}


@dataclass(frozen=True)
class AssociatedSymbol:
    file: str
    qualname: str
    requirement_ids: tuple[str, ...]


# --- byte coordinates ------------------------------------------------------------------
class _Source:
    def __init__(self, data: bytes) -> None:
        self.data = data
        self.lines = data.splitlines(keepends=True)
        self.starts: list[int] = []
        off = 0
        for ln in self.lines:
            self.starts.append(off)
            off += len(ln)
        self.starts.append(off)  # sentinel for a position at EOF

    def abs(self, lineno: int, col: int) -> int:
        return self.starts[lineno - 1] + col

    def span(self, node: ast.AST) -> tuple[int, int]:
        return (self.abs(node.lineno, node.col_offset), self.abs(node.end_lineno, node.end_col_offset))  # type: ignore[attr-defined]

    def line_col(self, pos: int) -> tuple[int, int]:
        lo, hi = 0, len(self.lines)
        while lo < hi:  # last line start <= pos
            mid = (lo + hi + 1) // 2
            if self.starts[mid - 1] <= pos:
                lo = mid
            else:
                hi = mid - 1
        line = max(lo, 1)
        return line, pos - self.starts[line - 1]


@dataclass
class _Candidate:
    family: str
    kind: str                      # compare | boolop | negate | remove_not
    node_index: int                # position in ast.walk order of the target node
    op_index: int
    loc: tuple[int, int]           # location span (absolute bytes)
    rng: tuple[int, int]           # minimal splice range
    repl: bytes
    node_span: tuple[int, int]
    parent: tuple[int, str, int | None] | None = None   # (parent walk index, field, list index)


def _find_one(pattern: re.Pattern[bytes], gap: bytes, wanted: set[bytes]) -> tuple[int, int, bytes] | None:
    hits = [(m.start(), m.end(), m.group(0)) for m in pattern.finditer(gap) if not m.group(0).startswith(b"#")]
    if len(hits) != 1 or hits[0][2] not in wanted:
        return None
    return hits[0]


# --- discovery -----------------------------------------------------------------------
def _walk_with_parents(tree: ast.Module) -> tuple[list[ast.AST], dict[int, tuple[int, str, int | None]]]:
    nodes = list(ast.walk(tree))
    index = {id(n): i for i, n in enumerate(nodes)}
    parents: dict[int, tuple[int, str, int | None]] = {}
    for i, n in enumerate(nodes):
        for fname, value in ast.iter_fields(n):
            if isinstance(value, ast.AST):
                parents[index[id(value)]] = (i, fname, None)
            elif isinstance(value, list):
                for j, item in enumerate(value):
                    if isinstance(item, ast.AST):
                        parents[index[id(item)]] = (i, fname, j)
    return nodes, parents


def _candidates(src: _Source, tree: ast.Module, nodes: list[ast.AST], parents: dict) -> tuple[list[_Candidate], list[dict]]:
    out: list[_Candidate] = []
    discards: list[dict] = []
    data = src.data

    def discard(node: ast.AST, family: str, reason: str, op_index: int = -1) -> None:
        s, e = src.span(node)
        discards.append({"file": None, "location": _loc_dict(src, s, e, op_index), "family": family, "reason": reason})

    for idx, node in enumerate(nodes):
        if isinstance(node, ast.Compare):
            ns, ne = src.span(node)
            operands = [node.left, *node.comparators]
            for i, op in enumerate(node.ops):
                if type(op) not in COMPARISON_SWAP:
                    continue
                gs = src.span(operands[i])[1]
                ge = src.span(operands[i + 1])[0]
                hit = _find_one(_CMP_GAP, data[gs:ge], {COMPARISON_TEXT[type(op)]})
                if hit is None:
                    discard(node, FAMILY_COMPARISON, "unlocatable_operator", i)
                    continue
                s, e = gs + hit[0], gs + hit[1]
                out.append(_Candidate(FAMILY_COMPARISON, "compare", idx, i, (s, e), (s, e),
                                      COMPARISON_TEXT[COMPARISON_SWAP[type(op)]], (ns, ne)))
        elif isinstance(node, ast.BoolOp):
            ns, ne = src.span(node)
            want = b"and" if isinstance(node.op, ast.And) else b"or"
            flip = b"or" if isinstance(node.op, ast.And) else b"and"
            toks = []
            ok = True
            for a, b in zip(node.values, node.values[1:]):
                gs, ge = src.span(a)[1], src.span(b)[0]
                hit = _find_one(_BOOL_GAP, data[gs:ge], {want})
                if hit is None:
                    ok = False
                    break
                toks.append((gs + hit[0], gs + hit[1]))
            if not ok:
                discard(node, FAMILY_CONNECTOR, "unlocatable_operator")
                continue
            s, e = toks[0][0], toks[-1][1]
            pieces, cur = [], s
            for ts, te in toks:
                pieces.append(data[cur:ts])
                pieces.append(flip)
                cur = te
            out.append(_Candidate(FAMILY_CONNECTOR, "boolop", idx, -1, (ns, ne), (s, e), b"".join(pieces), (ns, ne)))
        # Boolean_Negation: supported predicates (fixed list, 5.12)
        preds: list[tuple[ast.AST, tuple[int, str, int | None]]] = []
        if isinstance(node, (ast.If, ast.While, ast.IfExp)):
            preds.append((node.test, (idx, "test", None)))
        elif isinstance(node, ast.comprehension):
            for j, cond in enumerate(node.ifs):
                preds.append((cond, (idx, "ifs", j)))
        for pnode, parent in preds:
            ps, pe = src.span(pnode)
            out.append(_Candidate(FAMILY_NEGATION, "negate", nodes.index(pnode), -1, (ps, pe), (ps, pe),
                                  b"not (" + data[ps:pe] + b")", (ps, pe), parent))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            ns, ne = src.span(node)
            if data[ns:ns + 3] != b"not":
                discard(node, FAMILY_NEGATION, "unlocatable_operator")
                continue
            e = ns + 3
            while e < ne and data[e:e + 1] in (b" ", b"\t", b"\r", b"\n", b"\x0c"):
                e += 1
            out.append(_Candidate(FAMILY_NEGATION, "remove_not", idx, -1, (ns, ne), (ns, e), b"", (ns, ne),
                                  parents.get(idx)))
    return out, discards


def _loc_dict(src: _Source, s: int, e: int, op_index: int) -> dict:
    sl, sc = src.line_col(s)
    el, ec = src.line_col(e)
    return {"start_line": sl, "start_col_byte": sc, "end_line": el, "end_col_byte": ec, "operator_index": op_index}


# --- applying and verifying --------------------------------------------------------------
def _expected_dump(tree: ast.Module, nodes: list[ast.AST], c: _Candidate, parents: dict) -> str:
    t2 = copy.deepcopy(tree)
    n2 = list(ast.walk(t2))
    target = n2[c.node_index]
    if c.kind == "compare":
        target.ops[c.op_index] = COMPARISON_SWAP[type(target.ops[c.op_index])]()  # type: ignore[attr-defined]
    elif c.kind == "boolop":
        target.op = ast.Or() if isinstance(target.op, ast.And) else ast.And()  # type: ignore[attr-defined]
    else:
        pidx, fname, j = c.parent  # type: ignore[misc]
        parent = n2[pidx]
        new = ast.UnaryOp(op=ast.Not(), operand=target) if c.kind == "negate" else target.operand  # type: ignore[attr-defined]
        if j is None:
            setattr(parent, fname, new)
        else:
            getattr(parent, fname)[j] = new
    return ast.dump(t2, include_attributes=False)


def _try_apply(data: bytes, c: _Candidate, expected: str, filename: str) -> tuple[Splice, bytes] | None:
    """First attempt: minimal range. Second attempt: the whole node span in parentheses."""
    s, e = c.rng
    ns, ne = c.node_span
    attempts = [Splice(s, e, c.repl),
                Splice(ns, ne, b"(" + data[ns:s] + c.repl + data[e:ne] + b")")]
    for sp in attempts:
        mutated = sp.apply(data)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                tree = ast.parse(mutated, filename=filename)
        except (SyntaxError, ValueError, RecursionError):
            continue
        if ast.dump(tree, include_attributes=False) == expected:
            return sp, mutated
    return None


def _norm(node_or_tree: ast.AST) -> str:
    return ast.unparse(node_or_tree)


def _lines_text(src_lines: list[bytes], first: int, last: int) -> tuple[str, ...]:
    return tuple(ln.rstrip(b"\r\n").decode("utf-8") for ln in src_lines[first - 1:last])


def _make_diff(src: _Source, sp: Splice, mutated: bytes) -> SourceDiff:
    m = _Source(mutated)
    first, _ = src.line_col(sp.start)
    last_o, _ = src.line_col(max(sp.end - 1, sp.start))
    last_m, _ = m.line_col(max(sp.start + len(sp.replacement) - 1, sp.start))
    return SourceDiff(first, _lines_text(src.lines, first, last_o), _lines_text(m.lines, first, last_m))


def _function_nodes(tree: ast.Module, qual: str) -> list[ast.AST]:
    parts = qual.split(".")
    found: list[ast.AST] = []

    def walk(body: list[ast.stmt], i: int) -> None:
        for node in body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == parts[i]:
                if i == len(parts) - 1:
                    if not isinstance(node, ast.ClassDef):
                        found.append(node)
                else:
                    walk(node.body, i + 1)

    walk(tree.body, 0)
    return found


def _mutant_id(prod_digest: str, file: str, qual: str, loc: Location, family: str, orig: str, repl: str) -> str:
    rec = [prod_digest, file, qual, loc.as_list(), family, orig, repl]
    return "m1-" + sha256_hex(canonical.encode(rec))


def generate_for_file(
    file: str,
    data: bytes,
    symbols: list[AssociatedSymbol],
    production_code_digest: str,
) -> tuple[list[Mutant], list[dict]]:
    """Generate and verify every Mutant for one Production_Code file."""
    src = _Source(data)
    tree = ast.parse(data, filename=file)
    nodes, parents = _walk_with_parents(tree)

    # Eligible regions: body statements of each associated function (not decorators, defaults, annotations).
    regions: list[tuple[int, int, str, tuple[str, ...]]] = []
    for sym in symbols:
        for fn in _function_nodes(tree, sym.qualname):
            body = fn.body  # type: ignore[attr-defined]
            regions.append((src.span(body[0])[0], src.span(body[-1])[1], sym.qualname, sym.requirement_ids))

    cands, discards = _candidates(src, tree, nodes, parents)
    for d in discards:
        d["file"] = file
    mutants: list[Mutant] = []
    for c in cands:
        ns, ne = c.node_span
        covering = [r for r in regions if r[0] <= c.loc[0] and c.loc[1] <= r[1] and r[0] <= ns and ne <= r[1]]
        if not covering:
            continue
        owner = max(covering, key=lambda r: (r[0], -r[1]))  # innermost: latest start, then earliest end
        reqs = tuple(sorted({q for r in covering for q in r[3]}))
        orig_node = nodes[c.node_index]
        expected = _expected_dump(tree, nodes, c, parents)
        loc = Location(*src.line_col(c.loc[0]), *src.line_col(c.loc[1]), c.op_index)
        loc_d = _loc_dict(src, c.loc[0], c.loc[1], c.op_index)

        def drop(reason: str) -> None:
            discards.append({"file": file, "location": loc_d, "family": c.family, "reason": reason})

        # normalized original and replacement of the mutated sub-expression
        t2 = copy.deepcopy(tree)
        n2 = list(ast.walk(t2))
        tgt = n2[c.node_index]
        orig_norm = _norm(orig_node)
        if c.kind == "compare":
            tgt.ops[c.op_index] = COMPARISON_SWAP[type(tgt.ops[c.op_index])]()  # type: ignore[attr-defined]
            repl_norm = _norm(tgt)
        elif c.kind == "boolop":
            tgt.op = ast.Or() if isinstance(tgt.op, ast.And) else ast.And()  # type: ignore[attr-defined]
            repl_norm = _norm(tgt)
        elif c.kind == "negate":
            repl_norm = _norm(ast.UnaryOp(op=ast.Not(), operand=tgt))
        else:
            repl_norm = _norm(tgt.operand)  # type: ignore[attr-defined]

        applied = _try_apply(data, c, expected, file)
        if applied is None:
            drop("structure_mismatch")
            continue
        sp, mutated = applied
        if mutated == data or expected == ast.dump(tree, include_attributes=False):
            drop("no_op")
            continue
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                compile(mutated, file, "exec", dont_inherit=True)
            invalid = False
        except Exception:  # noqa: BLE001 - parses but does not compile
            invalid = True
        mutants.append(Mutant(
            mutant_id=_mutant_id(production_code_digest, file, owner[2], loc, c.family, orig_norm, repl_norm),
            file=file, qualified_symbol=owner[2], location=loc, family=c.family,
            original_norm=orig_norm, replacement_norm=repl_norm, requirement_ids=reqs,
            mutant_source_sha256=sha256_hex(mutated), diff=_make_diff(src, sp, mutated),
            splice=sp, invalid=invalid,
        ))
    return mutants, discards


def _sort_key(m: Mutant, spans: dict[str, tuple[int, int]]) -> tuple:
    s, e = spans[m.mutant_id]
    return (m.file, s, e, m.location.operator_index, m.family, m.replacement_norm)


def generate(fixture: Any) -> Inventory:
    """Planned_Mutant_Inventory from Production_Code and Symbol_Associations only (5.14, 2.4).

    ``fixture`` is a registry Fixture. No Scenario test file is read."""
    m = fixture.manifest
    by_file: dict[str, list[AssociatedSymbol]] = {p: [] for p in m.production_files}
    for a in m.symbol_associations:
        for sym in a.symbols:
            rel, _, qual = sym.partition("::")
            by_file[rel].append(AssociatedSymbol(rel, qual, (a.requirement_id,)))
    # merge duplicate (file, qualname) associations into one symbol with the union of requirements
    merged: dict[str, list[AssociatedSymbol]] = {}
    for rel, syms in by_file.items():
        acc: dict[str, set[str]] = {}
        for s in syms:
            acc.setdefault(s.qualname, set()).update(s.requirement_ids)
        merged[rel] = [AssociatedSymbol(rel, q, tuple(sorted(r))) for q, r in sorted(acc.items())]

    all_mutants: list[Mutant] = []
    all_discards: list[dict] = []
    spans: dict[str, tuple[int, int]] = {}
    for rel in sorted(m.production_files):
        data = fixture.read(rel)
        src = _Source(data)
        ms, ds = generate_for_file(rel, data, merged[rel], fixture.production_code_digest)
        for mu in ms:
            spans[mu.mutant_id] = (src.abs(mu.location.start_line, mu.location.start_col_byte),
                                   src.abs(mu.location.end_line, mu.location.end_col_byte))
        all_mutants += ms
        all_discards += ds

    # uniqueness: no two Mutants may share an ID (or a derivation record)
    seen: dict[str, Mutant] = {}
    dups = []
    for mu in all_mutants:
        if mu.mutant_id in seen:
            dups.append(mu.mutant_id)
        seen[mu.mutant_id] = mu
    if dups:
        raise MutationError("mutant_id_collision", sorted(set(dups)))

    # sort key uses the span recorded per mutant (IDs are unique here)
    all_mutants.sort(key=lambda mu: _sort_key(mu, spans))
    all_discards.sort(key=lambda d: (d["file"], tuple(d["location"].values()), d["family"], d["reason"]))
    counts = {r: 0 for r in DISCARD_REASONS}
    for d in all_discards:
        counts[d["reason"]] += 1
    return Inventory(fixture.production_code_digest, tuple(all_mutants), counts, tuple(all_discards))
