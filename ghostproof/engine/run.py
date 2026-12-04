"""Run orchestration: the single engine entry point shared by the CLI and the Backend
(Requirements 1.4, 2.4, 6.2, 6.5, 7.1, 7.8, 12.4, 15.4, 15.5)."""

from __future__ import annotations

import os
import platform
import time
import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ghostproof.engine import config, evidence, markers, mutation, report as report_mod, runner
from ghostproof.engine.classify import (
    ExecutionResult, RunOutput, classify_baseline, classify_execution, exclusion_for,
)
from ghostproof.engine.digests import file_digest, production_code_digest, sha256_hex
from ghostproof.engine.markers import RunFailure
from ghostproof.engine.registry import FixtureRegistry, reverify

SCENARIOS = ("weak", "improved")


class UnknownFixture(KeyError):
    def __init__(self, fixture_id: str, valid: list[str]) -> None:
        super().__init__(fixture_id)
        self.fixture_id, self.valid = fixture_id, valid


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class _Budget:
    """Tracks the Run budget and the stop state (termination_failed)."""

    def __init__(self, deadline_s: float) -> None:
        self.deadline_at = time.monotonic() + deadline_s
        self.stopped = False

    def exhausted(self) -> bool:
        return time.monotonic() >= self.deadline_at


def _challenge_apply(fixture: Any, ch: Any) -> tuple[bytes | None, dict | None, str | None]:
    """(modified file bytes, diff record, failure reason). The find text must occur exactly once (6.5)."""
    original = fixture.read(ch.modification.file)
    find = ch.modification.find.encode("utf-8")
    n = original.count(find)
    if n != 1:
        return None, None, f"find text occurs {n} times, expected exactly once"
    start = original.index(find)
    sp = mutation.Splice(start, start + len(find), ch.modification.replace.encode("utf-8"))
    modified = sp.apply(original)
    diff = mutation._make_diff(mutation._Source(original), sp, modified)
    return modified, {"first_line": diff.first_line, "original_lines": list(diff.original_lines),
                      "mutated_lines": list(diff.mutated_lines)}, None


def _compiles(data: bytes, name: str) -> bool:
    import warnings
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            compile(data, name, "exec", dont_inherit=True)
        return True
    except Exception:  # noqa: BLE001
        return False


def run_fixture(
    fixture_id: str,
    *,
    environment_label: str,
    evidence_source: str,
    progress_callback: Callable[[int, int], None] | None = None,
    registry: FixtureRegistry | None = None,
    runner_cfg: runner.RunnerConfig | None = None,
    run_deadline_s: int = config.RUN_DEADLINE_S,
    evaluated_source_revision: str | None = None,
) -> dict:
    """Execute one full Run and return the Report dict. Raises RunFailure for Run-level failures
    (fixture integrity, marker errors, collection failures), UnknownFixture, UnsupportedPlatform."""
    runner.ensure_supported_platform()
    cfg = runner_cfg or runner.RunnerConfig()
    registry = registry or FixtureRegistry()
    fixtures, _ = registry.load_all()
    fixture = fixtures.get(fixture_id)
    if fixture is None:
        raise UnknownFixture(fixture_id, sorted(fixtures))
    problems = reverify(fixture)
    if problems:
        raise RunFailure("fixture_integrity_failed", "fixture integrity check failed",
                         {"problems": [{"path": p.path, "reason": p.reason} for p in problems]})

    started = _now()
    budget = _Budget(run_deadline_s)
    declared = {r.id for r in fixture.manifest.requirements}
    reqs = sorted(declared)
    cleanup_failures: list[dict] = []
    diagnostics: dict[str, Any] = {}

    def work_files(scenario: str) -> dict[str, bytes]:
        files = {p: fixture.read(p) for p in fixture.production_files}
        files.update({p: fixture.read(p) for p in fixture.scenario_test_files[scenario]})
        return files

    # 1. Claims from the tests' own markers
    claims: dict[str, dict[str, tuple[str, ...]]] = {}
    for sc in SCENARIOS:
        claims[sc], diag = markers.collect_claims(sc, work_files(sc), fixture.scenario_test_files[sc], declared,
                                                  deadline_at=budget.deadline_at, cfg=cfg)

    # 2. One shared inventory
    try:
        inv = mutation.generate(fixture)
    except mutation.MutationError as exc:
        raise RunFailure(exc.code, "mutant id collision", {"ids": exc.detail}) from None
    by_req: dict[str, list[mutation.Mutant]] = {r: [] for r in reqs}
    for m in inv.mutants:
        for r in m.requirement_ids:
            by_req[r].append(m)

    # 3. Controlled_Challenges (applied once; shared by both Scenarios)
    challenges = []
    for ch in fixture.manifest.controlled_challenges:
        data, diff, why = _challenge_apply(fixture, ch)
        challenges.append((ch, data, diff, why))
    by_req_ch = {r: [c for c in challenges if c[0].requirement_id == r] for r in reqs}

    # progress accounting: baseline samples + every mutant and challenge result, both Scenarios
    planned = 0
    for sc in SCENARIOS:
        for r in reqs:
            planned += (config.BASELINE_SAMPLE_COUNT if claims[sc].get(r) else 0) + len(by_req[r]) + len(by_req_ch[r])
    finished = 0

    def tick() -> None:
        nonlocal finished
        finished += 1
        if progress_callback:
            progress_callback(finished, planned)

    def execute(sc: str, ids: tuple[str, ...], override: tuple[str, bytes] | None, label: str) -> tuple[RunOutput, bool]:
        files = work_files(sc)
        digests = {p: file_digest(files[p]) for p in fixture.production_files}
        if override:
            files[override[0]] = override[1]
            digests[override[0]] = file_digest(override[1])
        ex = runner.execute(files, list(ids), production_paths=fixture.production_files,
                            expected_production_digest=production_code_digest(digests),
                            deadline_at=budget.deadline_at, cfg=cfg)
        cleanup_failures.extend(ex.cleanup_failures)
        if ex.run.process != "exited" or (ex.run.exit_status not in (0, 1) and len(diagnostics) < 20):
            diagnostics[label] = {"process": ex.run.process, **ex.diagnostics}
        if ex.termination_failed:
            budget.stopped = True
        return ex.run, ex.termination_failed

    def stopped_result(reason: str, code: str) -> dict:
        return evidence.excluded_result("NOT_RUN", code, reason)

    def not_run_now() -> dict | None:
        if budget.stopped:
            return stopped_result("run stopped", "run_stopped")
        if budget.exhausted():
            return stopped_result("run deadline exceeded", "run_deadline_exceeded")
        return None

    # 4. Baselines, then Mutants and challenges
    scenarios_out: dict[str, dict] = {}
    for sc in SCENARIOS:
        req_out: dict[str, dict] = {}
        baselines: dict[str, Any] = {}
        for r in reqs:
            ids = claims[sc].get(r, ())
            if not ids:
                baselines[r] = classify_baseline((), [])
                continue
            samples: list[RunOutput | None] = []
            for i in range(config.BASELINE_SAMPLE_COUNT):
                stop = not_run_now()
                if stop:
                    samples.append(RunOutput("run_budget"))
                else:
                    run, _ = execute(sc, ids, None, f"{sc}/{r}/baseline/{i + 1}")
                    samples.append(run)
                tick()
            baselines[r] = classify_baseline(ids, samples)
        for r in reqs:
            ids = claims[sc].get(r, ())
            b = baselines[r]
            excl = exclusion_for(b.outcome)
            mres: dict[str, dict] = {}
            cres: dict[str, dict] = {}
            for m in by_req[r]:
                if excl:
                    res = evidence.excluded_result(excl.outcome, excl.error_code, excl.reason)
                elif (stop := not_run_now()):
                    res = stop
                elif m.invalid:
                    res = evidence.result_dict(classify_execution(ids, None, invalid_mutant=True))
                else:
                    original = fixture.read(m.file)
                    run, _ = execute(sc, ids, (m.file, m.mutated_bytes(original)), f"{sc}/{r}/{m.mutant_id}")
                    res = evidence.result_dict(classify_execution(ids, run))
                mres[m.mutant_id] = res
                tick()
            for ch, data, diff, why in by_req_ch[r]:
                if excl:
                    res = evidence.excluded_result(excl.outcome, excl.error_code, excl.reason)
                elif (stop := not_run_now()):
                    res = stop
                elif data is None:
                    res = evidence.excluded_result("INFRASTRUCTURE_ERROR", "challenge_apply_failed",
                                                   "challenge source modification could not be applied")
                    res["detail"] = {"why": why}
                elif not _compiles(data, ch.modification.file):
                    res = evidence.result_dict(classify_execution(ids, None, invalid_mutant=True))
                else:
                    run, _ = execute(sc, ids, (ch.modification.file, data), f"{sc}/{r}/{ch.challenge_id}")
                    res = evidence.result_dict(classify_execution(ids, run))
                cres[ch.challenge_id] = res
                tick()
            req_out[r] = {
                "claim": list(ids),
                "baseline": {"outcome": b.outcome, "error_code": b.error_code, "reason": b.reason, "detail": b.detail,
                             "samples": [{"status": _sample_status(ph), "phase_results": [evidence.phase_dict(p) for p in ph]}
                                         for ph in b.samples]},
                "mutant_results": mres, "challenge_results": cres,
                "summary": evidence.summarize(len(by_req[r]), mres, cres),
            }
        scenarios_out[sc] = {"requirements": req_out}

    mutants_by_req = {r: [m.mutant_id for m in by_req[r]] for r in reqs}
    scen_sorted = {k: scenarios_out[k] for k in ("improved", "weak")}
    payload = {
        "schema_version": config.SCHEMA_VERSION,
        "comparable_inputs": evidence.comparable_inputs(fixture, run_deadline_s, int(cfg.execution_timeout_s)),
        "production_code_digest": fixture.production_code_digest,
        "scenario_test_digests": {sc: {p: fixture.file_digests[p] for p in sorted(fixture.scenario_test_files[sc])}
                                  for sc in ("improved", "weak")},
        "labels": dict(evidence.LABELS),
        "mutation": {
            "inventory": [_mutant_json(m) for m in inv.mutants],
            "discards": {"counts": inv.discard_counts, "records": list(inv.discard_records)},
        },
        "controlled_challenges": [
            {"challenge_id": ch.challenge_id, "requirement_id": ch.requirement_id, "description": ch.description,
             "source_sha256": sha256_hex(data) if data is not None else None, "diff": diff}
            for ch, data, diff, _ in challenges],
        "scenarios": scen_sorted,
        "comparisons": evidence.comparisons(mutants_by_req, scenarios_out),
    }

    status, failure = "completed", None
    if budget.stopped:
        status, failure = "failed", "termination_failed"
    elif budget.exhausted() and any(
            r["outcome"] == "NOT_RUN" and r["error_code"] == "run_deadline_exceeded"
            for sc in scenarios_out.values() for rq in sc["requirements"].values()
            for r in [*rq["mutant_results"].values(), *rq["challenge_results"].values()]):
        status, failure = "failed", "run deadline exceeded"
    elif any(rq["baseline"]["outcome"] == "NOT_RUN" for sc in scenarios_out.values() for rq in sc["requirements"].values()):
        status, failure = "failed", "run deadline exceeded"

    metadata = {
        "run_id": str(uuid.uuid4()), "evidence_source": evidence_source, "run_status": status, "failure": failure,
        "started_at": started, "finished_at": _now(), "durations": {},
        "provenance": {
            "evaluated_source_revision": evaluated_source_revision or os.environ.get("GHOSTPROOF_SOURCE_REVISION", "unknown"),
            "python_version": platform.python_version(), "os": f"{platform.system()} {platform.release()}",
            "environment_label": environment_label, "deployment": {},
        },
        "diagnostics": diagnostics, "cleanup_failures": cleanup_failures,
    }
    rep = report_mod.build_report(payload, metadata)
    report_mod.validate_report(rep)
    return rep


def _sample_status(phases: tuple) -> str:
    if phases and all(p.setup == "passed" and p.call == "passed" and p.teardown == "passed" for p in phases):
        return "pass"
    return "fail" if any(p.call == "failed" for p in phases) else "inconclusive"


def _mutant_json(m: mutation.Mutant) -> dict:
    loc = m.location
    return {
        "mutant_id": m.mutant_id, "file": m.file, "qualified_symbol": m.qualified_symbol,
        "location": {"start_line": loc.start_line, "start_col_byte": loc.start_col_byte, "end_line": loc.end_line,
                     "end_col_byte": loc.end_col_byte, "operator_index": loc.operator_index},
        "family": m.family, "original_norm": m.original_norm, "replacement_norm": m.replacement_norm,
        "requirement_ids": list(m.requirement_ids), "mutant_source_sha256": m.mutant_source_sha256,
        "diff": {"first_line": m.diff.first_line, "original_lines": list(m.diff.original_lines),
                 "mutated_lines": list(m.diff.mutated_lines)},
    }
