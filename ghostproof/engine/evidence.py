"""Evidence aggregation: per-requirement summaries, comparisons, Comparable_Inputs (Requirements 5.10, 6.3, 6.4,
7.5, 7.6, 10.1 to 10.12, 11.2, 11.8, 11.10).

Results are plain JSON-like dicts so they serialize to Canonical_JSON without conversion."""

from __future__ import annotations

import sys
from importlib import metadata
from typing import Any

from ghostproof.engine import config, runner
from ghostproof.engine.classify import OUTCOMES, ExecutionResult, PhaseResult
from ghostproof.engine.mutation import COMPARISON_TEXT, FAMILIES

CONCLUSIVE = ("KILLED", "SURVIVED")

LIMITATIONS_STATEMENT = (
    "GhostProof measures fault detection by the claimed tests on one synthetic experiment. It does not prove "
    "correctness or complete requirement satisfaction, does not infer line coverage, and does not classify "
    "surviving mutants as equivalent or non-equivalent. Baseline stability sampling does not prove the tests are "
    "free of flakiness. Integrity checks and evidence hashes detect changes relative to reviewed inputs and do "
    "not establish authenticity."
)

LABELS = {
    "generated_mutants": "requirement-associated",
    "baseline_method": "stability sampling",
    "survivor": "not detected by the claimed tests",
    "controlled_challenge": "predeclared controlled challenge",
}


def phase_dict(p: PhaseResult) -> dict:
    return {"node_id": p.node_id, "collection": p.collection, "setup": p.setup, "call": p.call,
            "teardown": p.teardown, "error_code": p.error_code}


def result_dict(r: ExecutionResult) -> dict:
    return {"outcome": r.outcome, "error_code": r.error_code, "reason": r.reason, "detail": r.detail,
            "phase_results": [phase_dict(p) for p in r.phase_results]}


def excluded_result(outcome: str, error_code: str | None, reason: str) -> dict:
    return {"outcome": outcome, "error_code": error_code, "reason": reason, "detail": {}, "phase_results": []}


def empty_counts() -> dict[str, int]:
    return {o: 0 for o in OUTCOMES}


def summarize(planned_mutants: int, mutant_results: dict[str, dict], challenge_results: dict[str, dict]) -> dict:
    """Per (scenario, requirement) summary. Controlled_Challenge results are never counted (6.4)."""
    counts = empty_counts()
    for r in mutant_results.values():
        counts[r["outcome"]] += 1
    killed, survived = counts["KILLED"], counts["SURVIVED"]
    conclusive = killed + survived
    inconclusive = any(r["outcome"] not in CONCLUSIVE for r in [*mutant_results.values(), *challenge_results.values()])
    return {
        "planned_mutants": planned_mutants,
        "counts": counts,
        "adequacy": {"killed": killed, "conclusive": conclusive} if conclusive else "N/A",
        "incomplete_analysis": inconclusive,
    }


def comparisons(mutants_by_req: dict[str, list[str]], scenarios: dict[str, dict]) -> dict[str, dict[str, list[str]]]:
    """Mutants whose Outcome differs between suites (10.7) and improved survivors (10.8), in inventory order."""
    out: dict[str, dict[str, list[str]]] = {}
    for req in sorted(mutants_by_req):
        w = scenarios["weak"]["requirements"][req]["mutant_results"]
        i = scenarios["improved"]["requirements"][req]["mutant_results"]
        ids = mutants_by_req[req]
        out[req] = {
            "weak_survived_improved_killed": [m for m in ids if w[m]["outcome"] == "SURVIVED" and i[m]["outcome"] == "KILLED"],
            "weak_killed_improved_survived": [m for m in ids if w[m]["outcome"] == "KILLED" and i[m]["outcome"] == "SURVIVED"],
            "improved_survived": [m for m in ids if i[m]["outcome"] == "SURVIVED"],
        }
    return out


def runtime_versions() -> dict[str, str]:
    out = {"python": f"{sys.version_info.major}.{sys.version_info.minor}"}
    for pkg in ("pytest", "pluggy", "iniconfig", "packaging"):
        try:
            out[pkg] = metadata.version(pkg)
        except metadata.PackageNotFoundError:
            out[pkg] = "not installed"
    return out


def operator_config() -> dict[str, Any]:
    from ghostproof.engine.mutation import COMPARISON_SWAP
    return {
        "families": list(FAMILIES),
        "comparison_mapping": {COMPARISON_TEXT[k].decode(): COMPARISON_TEXT[v].decode() for k, v in COMPARISON_SWAP.items()},
        "predicate_node_types": ["If", "While", "IfExp", "comprehension.ifs"],
    }


def comparable_inputs(fixture: Any, run_deadline_s: int, execution_timeout_s: int) -> dict[str, Any]:
    return {
        "engine_version": config.ENGINE_VERSION,
        "schema_version": config.SCHEMA_VERSION,
        "fixture_id": fixture.fixture_id,
        "manifest_digest": fixture.manifest_digest,
        "file_digests": {k: fixture.file_digests[k] for k in sorted(fixture.file_digests)},
        "operator_config": operator_config(),
        "pytest_argv_template": list(runner.ARGV_TEMPLATE),
        "execution_config": {
            "execution_timeout_s": execution_timeout_s,
            "run_deadline_s": run_deadline_s,
            "baseline_sample_count": config.BASELINE_SAMPLE_COUNT,
            "environment": dict(sorted(runner.ENV_TEMPLATE.items())),
            "trusted_ini_sha256": runner.TRUSTED_INI_SHA256,
            "output_cap_bytes": config.OUTPUT_CAP_BYTES,
            "record_cap_bytes": config.RECORD_CAP_BYTES,
            "diagnostic_cap_bytes": config.DIAGNOSTIC_CAP_BYTES,
        },
        "runtime_versions": runtime_versions(),
    }
