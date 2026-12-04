"""Fixture_Manifest model, strict parser and printer (Requirements 3.1 to 3.7, 6.1)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from ghostproof.engine import canonical

MANIFEST_PATH = "ghostproof-fixture.json"
FIXTURE_ID_RE = re.compile(r"^[a-z][a-z0-9_-]{1,63}$")
REQUIREMENT_ID_RE = re.compile(r"^[A-Z]{2,8}-[0-9]{1,4}$")
CHALLENGE_ID_RE = REQUIREMENT_ID_RE
DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")
SCENARIO_NAMES = ("weak", "improved")


class ManifestError(ValueError):
    """Names the JSON-pointer location and the reason."""

    def __init__(self, location: str, reason: str) -> None:
        super().__init__(f"{location or '<root>'}: {reason}")
        self.location = location
        self.reason = reason


@dataclass(frozen=True)
class Requirement:
    id: str
    text: str


@dataclass(frozen=True)
class SymbolAssociation:
    requirement_id: str
    symbols: tuple[str, ...]


@dataclass(frozen=True)
class SourceModification:
    file: str
    find: str
    replace: str


@dataclass(frozen=True)
class ControlledChallenge:
    challenge_id: str
    requirement_id: str
    description: str
    modification: SourceModification


@dataclass(frozen=True)
class ScenarioDecl:
    name: str
    test_files: tuple[str, ...]


@dataclass(frozen=True)
class Manifest:
    manifest_version: int
    fixture_id: str
    title: str
    description: str
    requirements: tuple[Requirement, ...]
    production_files: tuple[str, ...]
    symbol_associations: tuple[SymbolAssociation, ...]
    allowed_files: tuple[str, ...]
    file_digests: dict[str, str]
    scenarios: tuple[ScenarioDecl, ...]
    controlled_challenges: tuple[ControlledChallenge, ...]


# --- helpers -----------------------------------------------------------------
def _p(parent: str, key: Any) -> str:
    return parent + "/" + str(key).replace("~", "~0").replace("/", "~1")


def _obj(v: Any, loc: str, required: tuple[str, ...]) -> dict[str, Any]:
    if not isinstance(v, dict):
        raise ManifestError(loc, "expected an object")
    for k in required:
        if k not in v:
            raise ManifestError(_p(loc, k), "missing required field")
    for k in v:
        if k not in required:
            raise ManifestError(_p(loc, k), "unknown field")
    return v


def _str(v: Any, loc: str) -> str:
    if not isinstance(v, str) or not v:
        raise ManifestError(loc, "expected a non-empty string")
    return v


def _str_list(v: Any, loc: str, *, non_empty: bool = False, unique: bool = True) -> tuple[str, ...]:
    if not isinstance(v, list):
        raise ManifestError(loc, "expected a list of strings")
    if non_empty and not v:
        raise ManifestError(loc, "list must not be empty")
    out: list[str] = []
    seen: set[str] = set()
    for i, item in enumerate(v):
        s = _str(item, _p(loc, i))
        if unique and s in seen:
            raise ManifestError(_p(loc, i), f"duplicate entry {s!r}")
        seen.add(s)
        out.append(s)
    return tuple(out)


# --- parser ------------------------------------------------------------------
_TOP = ("manifest_version", "fixture_id", "title", "description", "requirements", "production_files",
        "symbol_associations", "scenarios", "controlled_challenges", "allowed_files", "file_digests")


def parse_manifest(data: bytes | str) -> Manifest:
    """Strictly parse Fixture_Manifest bytes. Raises ManifestError naming location and reason."""
    raw = data.encode("utf-8") if isinstance(data, str) else data
    try:
        doc = canonical.decode(raw)
    except canonical.CanonicalError as exc:
        raise ManifestError(exc.location, exc.reason) from None
    top = _obj(doc, "", _TOP)

    if top["manifest_version"] != 1 or isinstance(top["manifest_version"], bool):
        raise ManifestError("/manifest_version", "unsupported manifest_version (expected 1)")
    fixture_id = _str(top["fixture_id"], "/fixture_id")
    if not FIXTURE_ID_RE.match(fixture_id):
        raise ManifestError("/fixture_id", "does not match the Fixture_ID pattern")
    title = _str(top["title"], "/title")
    description = _str(top["description"], "/description")

    reqs_raw = top["requirements"]
    if not isinstance(reqs_raw, list) or not reqs_raw:
        raise ManifestError("/requirements", "expected a non-empty list")
    reqs: list[Requirement] = []
    declared: set[str] = set()
    for i, r in enumerate(reqs_raw):
        loc = _p("/requirements", i)
        o = _obj(r, loc, ("id", "text"))
        rid = _str(o["id"], _p(loc, "id"))
        if not REQUIREMENT_ID_RE.match(rid):
            raise ManifestError(_p(loc, "id"), "does not match the requirement id pattern")
        if rid in declared:
            raise ManifestError(_p(loc, "id"), f"duplicate requirement identifier {rid!r}")
        declared.add(rid)
        reqs.append(Requirement(rid, _str(o["text"], _p(loc, "text"))))

    production = _str_list(top["production_files"], "/production_files", non_empty=True)
    allowed = _str_list(top["allowed_files"], "/allowed_files", non_empty=True)

    assoc_raw = top["symbol_associations"]
    if not isinstance(assoc_raw, list):
        raise ManifestError("/symbol_associations", "expected a list")
    assocs: list[SymbolAssociation] = []
    for i, a in enumerate(assoc_raw):
        loc = _p("/symbol_associations", i)
        o = _obj(a, loc, ("requirement_id", "symbols"))
        rid = _str(o["requirement_id"], _p(loc, "requirement_id"))
        if rid not in declared:
            raise ManifestError(_p(loc, "requirement_id"), f"undeclared requirement identifier {rid!r}")
        syms = _str_list(o["symbols"], _p(loc, "symbols"), non_empty=True)
        for j, s in enumerate(syms):
            rel, sep, qual = s.partition("::")
            if not sep or not rel or not qual or "::" in qual:
                raise ManifestError(_p(_p(loc, "symbols"), j), "symbol must be '<relpath>::<dotted qualname>'")
            if rel not in production:
                raise ManifestError(_p(_p(loc, "symbols"), j), f"file {rel!r} is not in production_files")
            if not all(part.isidentifier() for part in qual.split(".")):
                raise ManifestError(_p(_p(loc, "symbols"), j), "qualified name is not a dotted identifier path")
        assocs.append(SymbolAssociation(rid, syms))

    sc_raw = top["scenarios"]
    if not isinstance(sc_raw, dict):
        raise ManifestError("/scenarios", "expected an object")
    for k in sc_raw:
        if k not in SCENARIO_NAMES:
            raise ManifestError(_p("/scenarios", k), "unknown scenario (only 'weak' and 'improved')")
    for k in SCENARIO_NAMES:
        if k not in sc_raw:
            raise ManifestError(_p("/scenarios", k), "missing required scenario")
    scenarios = []
    for name in SCENARIO_NAMES:
        loc = _p("/scenarios", name)
        o = _obj(sc_raw[name], loc, ("test_files",))
        scenarios.append(ScenarioDecl(name, _str_list(o["test_files"], _p(loc, "test_files"), non_empty=True)))

    ch_raw = top["controlled_challenges"]
    if not isinstance(ch_raw, list):
        raise ManifestError("/controlled_challenges", "expected a list")
    if len(ch_raw) != 1:
        raise ManifestError("/controlled_challenges", "exactly one Controlled_Challenge is required")
    challenges = []
    for i, c in enumerate(ch_raw):
        loc = _p("/controlled_challenges", i)
        o = _obj(c, loc, ("id", "requirement_id", "description", "modification"))
        cid = _str(o["id"], _p(loc, "id"))
        if not CHALLENGE_ID_RE.match(cid):
            raise ManifestError(_p(loc, "id"), "does not match the challenge id pattern")
        rid = _str(o["requirement_id"], _p(loc, "requirement_id"))
        if rid not in declared:
            raise ManifestError(_p(loc, "requirement_id"), f"undeclared requirement identifier {rid!r}")
        m = _obj(o["modification"], _p(loc, "modification"), ("file", "find", "replace"))
        mfile = _str(m["file"], _p(_p(loc, "modification"), "file"))
        if mfile not in production:
            raise ManifestError(_p(_p(loc, "modification"), "file"), f"file {mfile!r} is not in production_files")
        find = _str(m["find"], _p(_p(loc, "modification"), "find"))
        if not isinstance(m["replace"], str):
            raise ManifestError(_p(_p(loc, "modification"), "replace"), "expected a string")
        if m["replace"] == find:
            raise ManifestError(_p(_p(loc, "modification"), "replace"), "replacement equals the original text")
        challenges.append(ControlledChallenge(cid, rid, _str(o["description"], _p(loc, "description")),
                                              SourceModification(mfile, find, m["replace"])))

    fd_raw = top["file_digests"]
    if not isinstance(fd_raw, dict):
        raise ManifestError("/file_digests", "expected an object")
    digests: dict[str, str] = {}
    for k, v in fd_raw.items():
        if k == MANIFEST_PATH:
            raise ManifestError(_p("/file_digests", k), "self-referential manifest digest")
        if not isinstance(v, str) or not DIGEST_RE.match(v):
            raise ManifestError(_p("/file_digests", k), "expected 64 lowercase hex characters")
        digests[k] = v

    return Manifest(1, fixture_id, title, description, tuple(reqs), production, tuple(assocs), allowed,
                    digests, tuple(scenarios), tuple(challenges))


# --- printer -----------------------------------------------------------------
def manifest_to_dict(m: Manifest) -> dict[str, Any]:
    return {
        "manifest_version": m.manifest_version,
        "fixture_id": m.fixture_id,
        "title": m.title,
        "description": m.description,
        "requirements": [{"id": r.id, "text": r.text} for r in m.requirements],
        "production_files": list(m.production_files),
        "symbol_associations": [{"requirement_id": a.requirement_id, "symbols": list(a.symbols)}
                                for a in m.symbol_associations],
        "scenarios": {s.name: {"test_files": list(s.test_files)} for s in m.scenarios},
        "controlled_challenges": [
            {"id": c.challenge_id, "requirement_id": c.requirement_id, "description": c.description,
             "modification": {"file": c.modification.file, "find": c.modification.find,
                              "replace": c.modification.replace}}
            for c in m.controlled_challenges],
        "allowed_files": list(m.allowed_files),
        "file_digests": {k: m.file_digests[k] for k in sorted(m.file_digests)},
    }


def print_manifest(m: Manifest) -> bytes:
    """Format a Manifest as reviewable JSON (indented, UTF-8, trailing newline) that
    parse_manifest accepts."""
    text = json.dumps(manifest_to_dict(m), indent=2, ensure_ascii=False)
    return (text + "\n").encode("utf-8")
