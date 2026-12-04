"""Fixture_Registry: load only reviewed, bundled Fixtures and exclude anything that fails
integrity (Requirements 1.1 to 1.6, 1.8 to 1.10, 2.1 to 2.3, 2.6)."""

from __future__ import annotations

import ast
import os
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from ghostproof.engine.digests import file_digest, manifest_digest, production_code_digest
from ghostproof.engine.manifest import MANIFEST_PATH, Manifest, ManifestError, parse_manifest

BUNDLED_FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"

_CODING_RE = re.compile(rb"^[ \t\f]*#.*?coding[:=][ \t]*([-\w.]+)")
_UTF8_NAMES = {"utf-8", "utf8", "utf_8", "u8", "utf", "cp65001"}


@dataclass(frozen=True)
class ExclusionRecord:
    fixture_id: str
    path: str
    reason: str


@dataclass(frozen=True)
class Fixture:
    fixture_id: str
    root: Path
    manifest: Manifest
    manifest_bytes: bytes
    manifest_digest: str
    file_digests: dict[str, str]
    production_code_digest: str

    @property
    def production_files(self) -> tuple[str, ...]:
        return self.manifest.production_files

    @property
    def scenario_test_files(self) -> dict[str, tuple[str, ...]]:
        return {s.name: s.test_files for s in self.manifest.scenarios}

    def read(self, relpath: str) -> bytes:
        """Exact bytes of one Allowed_File (never decoded or normalized)."""
        if relpath not in self.manifest.allowed_files:
            raise KeyError(relpath)
        return (self.root / relpath).read_bytes()


class _Exclude(Exception):
    def __init__(self, records: list[ExclusionRecord]) -> None:
        super().__init__(records)
        self.records = records


def _unsafe_path(p: str) -> bool:
    if not p or p.startswith("/") or "\\" in p or "\x00" in p or re.match(r"^[A-Za-z]:", p):
        return True
    parts = PurePosixPath(p).parts
    return any(part in ("..", ".") for part in parts) or p != str(PurePosixPath(p))


def _manifest_paths(m: Manifest) -> list[str]:
    paths = [*m.allowed_files, *m.production_files, *m.file_digests]
    for s in m.scenarios:
        paths += list(s.test_files)
    for a in m.symbol_associations:
        paths += [sym.partition("::")[0] for sym in a.symbols]
    paths += [c.modification.file for c in m.controlled_challenges]
    return paths


def _scan(root: Path) -> tuple[set[str], list[str]]:
    """Return (relative file paths incl. symlinked files, symlinks escaping the root)."""
    files: set[str] = set()
    escapes: list[str] = []
    real_root = os.path.realpath(root)
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        # Interpreter bytecode caches (created by `pip install`, compileall or an in-process import) are not
        # fixture content: they are never copied into a Disposable_Copy and never executed. Only real
        # directories are skipped, so a symbolic link named __pycache__ is still checked.
        dirnames[:] = [d for d in dirnames if not (d == "__pycache__" and not os.path.islink(os.path.join(dirpath, d)))]
        for name in [*dirnames, *filenames]:
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            if os.path.islink(full):
                target = os.path.realpath(full)
                if os.path.commonpath([real_root, target]) != real_root:
                    escapes.append(rel)
                    continue
            if os.path.isfile(full):
                files.add(rel)
    return files, sorted(escapes)


def _resolve_symbol(tree: ast.Module, qual: str) -> int:
    """Number of function nodes the dotted qualified name resolves to."""
    parts = qual.split(".")

    def walk(body: list[ast.stmt], i: int) -> int:
        n = 0
        for node in body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == parts[i]:
                if i == len(parts) - 1:
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        n += 1
                else:
                    n += walk(node.body, i + 1)
        return n

    return walk(tree.body, 0)


def _encoding_problem(data: bytes) -> str | None:
    if data.startswith(b"\xef\xbb\xbf"):
        return "byte order mark"
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return "not valid UTF-8"
    for line in data.splitlines()[:2]:
        m = _CODING_RE.match(line)
        if m and m.group(1).decode("ascii", "replace").lower().replace("-", "_") not in {n.replace("-", "_") for n in _UTF8_NAMES}:
            return "non-UTF-8 coding declaration"
    return None


def _load_one(fixture_dir: Path) -> Fixture:
    fid = fixture_dir.name
    manifest_file = fixture_dir / MANIFEST_PATH
    if not manifest_file.is_file() or manifest_file.is_symlink():
        raise _Exclude([ExclusionRecord(fid, MANIFEST_PATH, "missing manifest")])
    mbytes = manifest_file.read_bytes()
    try:
        m = parse_manifest(mbytes)
    except ManifestError as exc:
        raise _Exclude([ExclusionRecord(fid, MANIFEST_PATH, f"invalid manifest: {exc}")]) from None
    if m.fixture_id != fid:
        raise _Exclude([ExclusionRecord(fid, MANIFEST_PATH, "fixture id does not match its directory name")])

    # 3: path escape
    bad = sorted({p for p in _manifest_paths(m) if _unsafe_path(p)})
    if bad:
        raise _Exclude([ExclusionRecord(fid, p, "path outside fixture root") for p in bad])

    # 4: symlinks that leave the root, then the actual file set
    actual, escapes = _scan(fixture_dir)
    if escapes:
        raise _Exclude([ExclusionRecord(fid, p, "symbolic link outside fixture root") for p in escapes])

    # 9: partition (also gives 2.2, 2.3, 2.6 structurally)
    manifest_set = {MANIFEST_PATH}
    prod, weak, imp = set(m.production_files), set(m.scenarios[0].test_files), set(m.scenarios[1].test_files)
    bad_part: set[str] = set()
    for a, b in ((prod, weak), (prod, imp), (weak, imp), (manifest_set, prod), (manifest_set, weak), (manifest_set, imp)):
        bad_part |= a & b
    expected = manifest_set | prod | weak | imp
    allowed = set(m.allowed_files)
    bad_part |= allowed ^ expected
    bad_part |= set(m.file_digests) ^ (allowed - manifest_set)
    if bad_part:
        raise _Exclude([ExclusionRecord(fid, p, "file partition mismatch") for p in sorted(bad_part)])

    # 1: every file present is allowed and every allowed file is present
    recs = [ExclusionRecord(fid, p, "file not in Allowed_Files") for p in sorted(actual - allowed)]
    recs += [ExclusionRecord(fid, p, "Allowed_Files entry missing") for p in sorted(allowed - actual)]
    if recs:
        raise _Exclude(recs)

    # 2: digests
    digests: dict[str, str] = {}
    recs = []
    for p in sorted(allowed - manifest_set):
        d = file_digest((fixture_dir / p).read_bytes())
        digests[p] = d
        if d != m.file_digests[p]:
            recs.append(ExclusionRecord(fid, p, "file digest mismatch"))
    if recs:
        raise _Exclude(recs)

    # 10: encoding; 11: symbols
    trees: dict[str, ast.Module] = {}
    recs = []
    for p in sorted(prod):
        data = (fixture_dir / p).read_bytes()
        problem = _encoding_problem(data)
        if problem:
            recs.append(ExclusionRecord(fid, p, "unsupported source encoding"))
            continue
        try:
            trees[p] = ast.parse(data, filename=p)
        except SyntaxError:
            recs.append(ExclusionRecord(fid, p, "production code does not parse"))
    if recs:
        raise _Exclude(recs)
    for a in m.symbol_associations:
        for sym in a.symbols:
            rel, _, qual = sym.partition("::")
            n = _resolve_symbol(trees[rel], qual)
            if n == 0:
                recs.append(ExclusionRecord(fid, sym, "missing symbol reference"))
            elif n > 1:
                recs.append(ExclusionRecord(fid, sym, "ambiguous symbol"))
    if recs:
        raise _Exclude(recs)

    return Fixture(
        fixture_id=fid, root=fixture_dir, manifest=m, manifest_bytes=mbytes,
        manifest_digest=manifest_digest(mbytes), file_digests=digests,
        production_code_digest=production_code_digest({p: digests[p] for p in prod}),
    )


class FixtureRegistry:
    """Discovers Fixtures below one directory. The default is the bundled ghostproof/fixtures/.

    Public use never passes a root: ``root`` exists so tests can load temporary fixtures."""

    def __init__(self, root: Path | None = None) -> None:
        self._root = Path(root) if root is not None else BUNDLED_FIXTURES_DIR
        self._fixtures: dict[str, Fixture] = {}
        self._exclusions: list[ExclusionRecord] = []
        self._loaded = False

    def load_all(self) -> tuple[dict[str, Fixture], list[ExclusionRecord]]:
        fixtures: dict[str, Fixture] = {}
        exclusions: list[ExclusionRecord] = []
        if self._root.is_dir():
            for d in sorted(self._root.iterdir(), key=lambda p: p.name):
                if not d.is_dir() or d.name.startswith((".", "_")):
                    continue
                if d.is_symlink():
                    exclusions.append(ExclusionRecord(d.name, d.name, "symbolic link outside fixture root"))
                    continue
                try:
                    fx = _load_one(d)
                except _Exclude as exc:
                    exclusions.extend(exc.records)
                else:
                    fixtures[fx.fixture_id] = fx
        self._fixtures, self._exclusions, self._loaded = fixtures, exclusions, True
        return dict(fixtures), list(exclusions)

    def get(self, fixture_id: str) -> Fixture | None:
        if not self._loaded:
            self.load_all()
        return self._fixtures.get(fixture_id)

    @property
    def exclusions(self) -> list[ExclusionRecord]:
        if not self._loaded:
            self.load_all()
        return list(self._exclusions)


def reverify(fixture: Fixture) -> list[ExclusionRecord]:
    """Repeat the Allowed_Files and File_Digest verification at Run start (1.4).

    Returns the problems found; an empty list means the Fixture is unchanged on disk."""
    fresh = FixtureRegistry(fixture.root.parent)
    loaded, excluded = fresh.load_all()
    if excluded and any(e.fixture_id == fixture.fixture_id for e in excluded):
        return [e for e in excluded if e.fixture_id == fixture.fixture_id]
    cur = loaded.get(fixture.fixture_id)
    if cur is None:
        return [ExclusionRecord(fixture.fixture_id, fixture.fixture_id, "fixture no longer present")]
    problems = []
    if cur.manifest_digest != fixture.manifest_digest:
        problems.append(ExclusionRecord(fixture.fixture_id, MANIFEST_PATH, "manifest digest changed"))
    if cur.production_code_digest != fixture.production_code_digest:
        problems.append(ExclusionRecord(fixture.fixture_id, "production code", "production code digest changed"))
    return problems
