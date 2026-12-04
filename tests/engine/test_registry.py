"""Tasks 5.1, 5.3: Fixture_Registry (Requirements 1.1 to 1.10, 2.1 to 2.3, 2.6)."""

from __future__ import annotations

import json
import os

import pytest

from ghostproof.engine import digests
from ghostproof.engine.registry import FixtureRegistry, reverify

PROD = "payment/retry.py"
WEAK = "tests_weak/test_retry.py"
IMP = "tests_improved/test_retry.py"
SRC = b"class RetryPolicy:\n    def should_retry(self, n):\n        return n < 3\n\n    def other(self):\n        pass\n"
FILES = {PROD: SRC, WEAK: b"def test_a():\n    pass\n", IMP: b"def test_b():\n    pass\n"}


def make(root, fid="demo", files=None, edit=None, write_manifest=True):
    files = dict(FILES if files is None else files)
    d = root / fid
    for rel, data in files.items():
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_bytes(data)
    m = {
        "manifest_version": 1, "fixture_id": fid, "title": "T", "description": "D",
        "requirements": [{"id": "REQ-1", "text": "x"}],
        "production_files": [PROD],
        "symbol_associations": [{"requirement_id": "REQ-1", "symbols": [f"{PROD}::RetryPolicy.should_retry"]}],
        "scenarios": {"weak": {"test_files": [WEAK]}, "improved": {"test_files": [IMP]}},
        "controlled_challenges": [{"id": "CC-1", "requirement_id": "REQ-1", "description": "d",
                                   "modification": {"file": PROD, "find": "n < 3", "replace": "n < 4"}}],
        "allowed_files": ["ghostproof-fixture.json", PROD, WEAK, IMP],
        "file_digests": {p: digests.file_digest(files[p]) for p in (PROD, WEAK, IMP) if p in files},
    }
    if edit:
        edit(m)
    if write_manifest:
        (d / "ghostproof-fixture.json").write_text(json.dumps(m))
    return d, m


def load(root):
    return FixtureRegistry(root).load_all()


def reasons(excl):
    return sorted((e.path, e.reason) for e in excl)


def test_valid_fixture_loads(tmp_path):
    make(tmp_path)
    fx, ex = load(tmp_path)
    assert ex == [] and list(fx) == ["demo"]
    f = fx["demo"]
    assert f.manifest_digest == digests.manifest_digest(f.manifest_bytes)
    assert f.production_code_digest == digests.production_code_digest({PROD: digests.file_digest(SRC)})
    assert f.read(PROD) == SRC and f.scenario_test_files == {"weak": (WEAK,), "improved": (IMP,)}
    with pytest.raises(KeyError):
        f.read("../x")


def test_default_root_is_bundled_directory_only():
    reg = FixtureRegistry()
    assert reg._root.name == "fixtures" and reg._root.parent.name == "ghostproof"


def test_get_and_ordering(tmp_path):
    make(tmp_path, "zeta")
    make(tmp_path, "alpha")
    reg = FixtureRegistry(tmp_path)
    fx, _ = reg.load_all()
    assert list(fx) == ["alpha", "zeta"] and reg.get("alpha") and reg.get("nope") is None


def test_ignores_non_fixture_entries(tmp_path):
    make(tmp_path)
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "_private").mkdir()
    (tmp_path / "README.txt").write_text("x")
    fx, ex = load(tmp_path)
    assert list(fx) == ["demo"] and ex == []


# --- Property 1 ----------------------------------------------------------------------
def test_extra_file_is_excluded(tmp_path):
    d, _ = make(tmp_path)
    (d / "payment" / "extra.py").write_text("x = 1\n")
    fx, ex = load(tmp_path)
    assert fx == {} and reasons(ex) == [("payment/extra.py", "file not in Allowed_Files")]


def test_conftest_and_ini_files_are_not_allowed(tmp_path):
    d, _ = make(tmp_path)
    (d / "conftest.py").write_text("")
    (d / "pytest.ini").write_text("")
    _, ex = load(tmp_path)
    assert {e.path for e in ex} == {"conftest.py", "pytest.ini"}


def test_missing_allowed_file_is_excluded(tmp_path):
    d, _ = make(tmp_path)
    (d / IMP).unlink()
    _, ex = load(tmp_path)
    assert reasons(ex) == [(IMP, "Allowed_Files entry missing")]


# --- Property 2 ----------------------------------------------------------------------
def test_digest_mismatch_is_excluded(tmp_path):
    d, _ = make(tmp_path)
    (d / PROD).write_bytes(SRC + b"# edit\n")
    fx, ex = load(tmp_path)
    assert fx == {} and reasons(ex) == [(PROD, "file digest mismatch")]


def test_crlf_edit_changes_digest(tmp_path):
    d, _ = make(tmp_path)
    (d / PROD).write_bytes(SRC.replace(b"\n", b"\r\n"))
    assert reasons(load(tmp_path)[1]) == [(PROD, "file digest mismatch")]


# --- Property 3 ----------------------------------------------------------------------
@pytest.mark.parametrize("bad", ["/etc/passwd", "../outside.py", "a/../../b.py", "a\\b.py", "./x.py", "C:/x.py"])
def test_path_escape_is_excluded(tmp_path, bad):
    make(tmp_path, edit=lambda m: m["allowed_files"].append(bad))
    fx, ex = load(tmp_path)
    assert fx == {} and (bad, "path outside fixture root") in reasons(ex)


def test_path_escape_in_test_files_and_digests(tmp_path):
    make(tmp_path, edit=lambda m: m["scenarios"]["weak"]["test_files"].append("../x.py"))
    assert ("../x.py", "path outside fixture root") in reasons(load(tmp_path)[1])


def test_symlink_outside_root_is_excluded(tmp_path):
    root = tmp_path / "fx"
    root.mkdir()
    secret = tmp_path / "secret.py"
    secret.write_text("x = 1\n")
    d, _ = make(root)
    os.symlink(secret, d / "payment" / "link.py")
    fx, ex = load(root)
    assert fx == {} and reasons(ex) == [("payment/link.py", "symbolic link outside fixture root")]


def test_symlinked_directory_outside_root_is_excluded(tmp_path):
    root = tmp_path / "fx"
    root.mkdir()
    out = tmp_path / "out"
    out.mkdir()
    d, _ = make(root)
    os.symlink(out, d / "linkdir")
    assert reasons(load(root)[1]) == [("linkdir", "symbolic link outside fixture root")]


def test_replaced_production_file_with_outside_symlink_is_excluded(tmp_path):
    root = tmp_path / "fx"
    root.mkdir()
    outside = tmp_path / "evil.py"
    outside.write_bytes(SRC)  # same bytes, so the digest alone would pass
    d, _ = make(root)
    (d / PROD).unlink()
    os.symlink(outside, d / PROD)
    assert reasons(load(root)[1]) == [(PROD, "symbolic link outside fixture root")]


def test_symlink_to_fixture_symlinked_root_is_excluded(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    make(real, "demo")
    root = tmp_path / "fx"
    root.mkdir()
    os.symlink(real / "demo", root / "demo")
    fx, ex = load(root)
    assert fx == {} and ex[0].reason == "symbolic link outside fixture root"


# --- Property 4 and the partition (check 9) ------------------------------------------
def test_scenario_files_overlap_with_production_is_excluded(tmp_path):
    make(tmp_path, edit=lambda m: m["scenarios"]["weak"]["test_files"].__setitem__(0, PROD))
    ex = load(tmp_path)[1]
    assert (PROD, "file partition mismatch") in reasons(ex)


def test_both_scenarios_sharing_a_test_file_is_excluded(tmp_path):
    make(tmp_path, edit=lambda m: m["scenarios"]["improved"]["test_files"].__setitem__(0, WEAK))
    assert any(e.reason == "file partition mismatch" for e in load(tmp_path)[1])


def test_allowed_files_must_match_declared_sets(tmp_path):
    make(tmp_path, edit=lambda m: m["allowed_files"].remove(IMP))
    assert (IMP, "file partition mismatch") in reasons(load(tmp_path)[1])


def test_file_digests_keys_must_match(tmp_path):
    def drop(m):
        del m["file_digests"][WEAK]
    make(tmp_path, edit=drop)
    assert (WEAK, "file partition mismatch") in reasons(load(tmp_path)[1])


def test_manifest_must_list_itself(tmp_path):
    make(tmp_path, edit=lambda m: m["allowed_files"].remove("ghostproof-fixture.json"))
    assert ("ghostproof-fixture.json", "file partition mismatch") in reasons(load(tmp_path)[1])


# --- manifest and directory problems --------------------------------------------------
def test_missing_manifest(tmp_path):
    make(tmp_path, write_manifest=False)
    ex = load(tmp_path)[1]
    assert reasons(ex) == [("ghostproof-fixture.json", "missing manifest")]


def test_invalid_manifest_reason_names_location(tmp_path):
    d, _ = make(tmp_path)
    (d / "ghostproof-fixture.json").write_text('{"manifest_version": 1}')
    ex = load(tmp_path)[1]
    assert ex[0].reason.startswith("invalid manifest: /") and "missing required field" in ex[0].reason


def test_fixture_id_must_match_directory(tmp_path):
    d, m = make(tmp_path, "demo")
    m["fixture_id"] = "other"
    (d / "ghostproof-fixture.json").write_text(json.dumps(m))
    assert load(tmp_path)[1][0].reason == "fixture id does not match its directory name"


# --- encoding (10) and symbols (11) --------------------------------------------------
@pytest.mark.parametrize("data", [
    b"\xef\xbb\xbfx = 1\n", b"x = '\xff'\n", b"# -*- coding: latin-1 -*-\nx = 1\n",
])
def test_unsupported_source_encoding(tmp_path, data):
    make(tmp_path, files={**FILES, PROD: data}, edit=lambda m: m["symbol_associations"].clear())
    assert reasons(load(tmp_path)[1]) == [(PROD, "unsupported source encoding")]


def test_utf8_cookie_is_accepted(tmp_path):
    src = b"# -*- coding: utf-8 -*-\nclass RetryPolicy:\n    def should_retry(self):\n        return 1\n"
    make(tmp_path, files={**FILES, PROD: src})
    assert load(tmp_path)[1] == []


def test_non_ascii_source_is_accepted(tmp_path):
    src = "class RetryPolicy:\n    def should_retry(self):\n        return 'é'\n".encode()
    make(tmp_path, files={**FILES, PROD: src})
    assert load(tmp_path)[1] == []


def test_missing_symbol(tmp_path):
    make(tmp_path, edit=lambda m: m["symbol_associations"][0].update(symbols=[f"{PROD}::RetryPolicy.nope"]))
    assert reasons(load(tmp_path)[1]) == [(f"{PROD}::RetryPolicy.nope", "missing symbol reference")]


def test_symbol_naming_a_class_is_not_a_function(tmp_path):
    make(tmp_path, edit=lambda m: m["symbol_associations"][0].update(symbols=[f"{PROD}::RetryPolicy"]))
    assert load(tmp_path)[1][0].reason == "missing symbol reference"


def test_ambiguous_symbol(tmp_path):
    src = b"class RetryPolicy:\n    def should_retry(self):\n        return 1\n    def should_retry(self):\n        return 2\n"
    make(tmp_path, files={**FILES, PROD: src})
    assert load(tmp_path)[1][0].reason == "ambiguous symbol"


def test_nested_function_symbol_resolves(tmp_path):
    src = b"def outer():\n    def inner():\n        return 1\n    return inner\n"
    make(tmp_path, files={**FILES, PROD: src},
         edit=lambda m: m["symbol_associations"][0].update(symbols=[f"{PROD}::outer.inner"]))
    assert load(tmp_path)[1] == []


def test_syntax_error_in_production_code(tmp_path):
    make(tmp_path, files={**FILES, PROD: b"def (:\n"}, edit=lambda m: m["symbol_associations"].clear())
    assert reasons(load(tmp_path)[1]) == [(PROD, "production code does not parse")]


# --- reverify (1.4) -------------------------------------------------------------------
def test_reverify_clean_and_after_tampering(tmp_path):
    d, _ = make(tmp_path)
    fx = load(tmp_path)[0]["demo"]
    assert reverify(fx) == []
    (d / PROD).write_bytes(SRC + b"#\n")
    problems = reverify(fx)
    assert problems and problems[0].reason == "file digest mismatch"
    (d / PROD).write_bytes(SRC)
    (d / "stray.py").write_text("")
    assert reverify(fx)[0].reason == "file not in Allowed_Files"


# --- bytecode caches are not fixture content -----------------------------------------------------
def test_pycache_directories_are_ignored(tmp_path):
    d, _ = make(tmp_path)
    (d / "payment" / "__pycache__").mkdir()
    (d / "payment" / "__pycache__" / "retry.cpython-312.pyc").write_bytes(b"\x00junk")
    (d / "__pycache__").mkdir()
    (d / "__pycache__" / "x.pyc").write_bytes(b"x")
    fx, ex = load(tmp_path)
    assert ex == [] and list(fx) == ["demo"]
    assert reverify(fx["demo"]) == []


def test_symlink_named_pycache_pointing_outside_is_still_excluded(tmp_path):
    root = tmp_path / "fx"
    root.mkdir()
    out = tmp_path / "out"
    out.mkdir()
    d, _ = make(root)
    os.symlink(out, d / "__pycache__")
    assert reasons(load(root)[1]) == [("__pycache__", "symbolic link outside fixture root")]


def test_a_file_named_pycache_is_not_ignored(tmp_path):
    d, _ = make(tmp_path)
    (d / "__pycache__").write_text("not a directory")
    assert reasons(load(tmp_path)[1]) == [("__pycache__", "file not in Allowed_Files")]
