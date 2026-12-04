"""Requirement 12.5: the Verification_Engine and the CLI run with Python 3.12, the standard library and pytest only."""

from __future__ import annotations

import subprocess
import sys

THIRD_PARTY_FORBIDDEN = {"fastapi", "starlette", "uvicorn", "pydantic", "anyio", "hypothesis", "httpx", "h11", "click"}


def test_engine_cli_and_controller_import_without_the_web_stack_or_dev_tools():
    code = (
        "import sys\n"
        "import ghostproof.engine.run, ghostproof.engine.snapshot, ghostproof.engine.report, ghostproof.cli, ghostproof.backend.controller\n"
        "print(sorted({m.split('.')[0] for m in sys.modules}))\n"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
    loaded = set(eval(out))  # a list of module names printed by the child
    assert not (loaded & THIRD_PARTY_FORBIDDEN), loaded & THIRD_PARTY_FORBIDDEN


def test_engine_modules_import_only_stdlib_and_pytest():
    import ast
    import pathlib
    stdlib = set(sys.stdlib_module_names)
    allowed = stdlib | {"ghostproof", "pytest", "_pytest"}
    bad = {}
    for p in pathlib.Path(__file__).resolve().parents[2].joinpath("ghostproof", "engine").glob("*.py"):
        for node in ast.walk(ast.parse(p.read_text())):
            mods = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) and node.level == 0 else []
            for m in mods:
                if m.split(".")[0] not in allowed:
                    bad.setdefault(p.name, set()).add(m)
    assert not bad, bad
