"""Task 5.2: structural checks of the bundled payment_retry Fixture (Requirements 1.7, 2.1, 2.2, 6.1, 6.6).

These tests do NOT assert the Requirement 21 targets. Demonstration tests are written only after the
human has reviewed and frozen CC-1 (Requirement 6.7)."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys

import pytest

from ghostproof.engine.mutation import generate
from ghostproof.engine.registry import FixtureRegistry


@pytest.fixture(scope="module")
def fx():
    fixtures, exclusions = FixtureRegistry().load_all()
    assert exclusions == []
    return fixtures


def test_registry_loads_exactly_one_fixture_without_exclusions(fx):
    assert list(fx) == ["payment_retry"]
    f = fx["payment_retry"]
    assert [r.id for r in f.manifest.requirements] == ["PAY-001", "PAY-003"]
    assert [c.challenge_id for c in f.manifest.controlled_challenges] == ["CC-1"]


def test_scenarios_share_production_code_and_differ_only_in_tests(fx):
    m = fx["payment_retry"].manifest
    weak, improved = (s.test_files for s in m.scenarios)
    assert weak == ("tests_weak/test_retry.py",) and improved == ("tests_improved/test_retry.py",)
    assert set(weak).isdisjoint(improved) and set(m.production_files).isdisjoint({*weak, *improved})


def test_cc1_find_text_occurs_exactly_once(fx):
    f = fx["payment_retry"]
    mod = f.manifest.controlled_challenges[0].modification
    assert f.read(mod.file).decode().count(mod.find) == 1


def test_cc1_is_distinct_from_every_generated_mutant(fx):
    """Requirement 6.6: CC-1 must not reproduce the bytes of any generated Mutant."""
    f = fx["payment_retry"]
    mod = f.manifest.controlled_challenges[0].modification
    original = f.read(mod.file)
    cc1 = original.decode().replace(mod.find, mod.replace, 1).encode()
    assert cc1 != original
    inv = generate(f)
    assert len(inv.mutants) >= 3
    mutated = {m.mutated_bytes(original) for m in inv.mutants if m.file == mod.file}
    assert cc1 not in mutated
    # and it is not an operator, connector, or negation change at all
    assert all(m.original_norm not in mod.find for m in inv.mutants)


def test_inventory_covers_associated_symbols_only_and_has_no_discards(fx):
    inv = generate(fx["payment_retry"])
    assert {m.qualified_symbol for m in inv.mutants} == {"RetryPolicy.is_transient", "RetryPolicy.should_retry"}
    assert inv.discard_counts == {"no_op": 0, "structure_mismatch": 0, "unlocatable_operator": 0}
    assert generate(fx["payment_retry"]).mutants == inv.mutants  # deterministic


@pytest.mark.parametrize("scenario", ["weak", "improved"])
def test_each_suite_passes_on_unmodified_code_with_plain_pytest(fx, scenario, tmp_path):
    src = fx["payment_retry"].root
    work = tmp_path / "work"
    shutil.copytree(src / "payment", work / "payment")
    shutil.copytree(src / f"tests_{scenario}", work / f"tests_{scenario}")
    env = {"PATH": "/usr/bin:/bin", "PYTHONPATH": str(work), "PYTHONDONTWRITEBYTECODE": "1",
           "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "HOME": str(tmp_path)}
    r = subprocess.run([sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "--noconftest", "-o", "addopts=",
                        "-o", "markers=req(id): requirement", "--strict-markers", f"--rootdir={work}", "-q",
                        f"tests_{scenario}"], cwd=work, env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr


def test_every_test_carries_a_requirement_marker():
    import ast
    from pathlib import Path
    base = FixtureRegistry().load_all()[0]["payment_retry"].root
    for scen in ("tests_weak", "tests_improved"):
        tree = ast.parse((base / scen / "test_retry.py").read_text())
        for fn in [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]:
            marks = [d for d in fn.decorator_list if isinstance(d, ast.Call) and ast.unparse(d.func) == "pytest.mark.req"]
            assert marks and all(isinstance(m.args[0], ast.Constant) and m.args[0].value in ("PAY-001", "PAY-003")
                                 for m in marks), (scen, fn.name)


# --- CC-1 freeze (human-approved 2026-12-04; see docs/fixtures/payment_retry.md) ---------------
FROZEN_UNMODIFIED_SHA256 = "36bc93440d5351b4d719c65f3d2afca75e7f1caaf5a383f6969f879fd6717997"
FROZEN_CC1_FILE_SHA256 = "69cc0a9f9371a79b96166cdc1ea1ed0eca5815e70e9679c020e3ffc766b4ad73"


def test_cc1_is_frozen_to_the_approved_modification_and_digests(fx):
    import hashlib
    f = fx["payment_retry"]
    cc = f.manifest.controlled_challenges[0]
    assert (cc.challenge_id, cc.requirement_id) == ("CC-1", "PAY-003")
    assert (cc.modification.file, cc.modification.find, cc.modification.replace) == (
        "payment/retry.py", "DEFAULT_MAX_ATTEMPTS = 3", "DEFAULT_MAX_ATTEMPTS = 4")
    original = f.read("payment/retry.py")
    assert hashlib.sha256(original).hexdigest() == FROZEN_UNMODIFIED_SHA256
    modified = original.decode().replace(cc.modification.find, cc.modification.replace, 1).encode()
    assert hashlib.sha256(modified).hexdigest() == FROZEN_CC1_FILE_SHA256


def test_requirement_texts_define_transient_and_total_attempts(fx):
    texts = {r.id: r.text for r in fx["payment_retry"].manifest.requirements}
    assert "not marked permanent" in texts["PAY-001"] and "500 to 599" in texts["PAY-001"]
    assert "at most 3 times in total" in texts["PAY-003"] and "1-based" in texts["PAY-003"]
