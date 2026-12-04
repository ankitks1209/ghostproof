"""Tasks 9.1 to 9.4: aggregation, Report model, strict parsing, hash, normalization
(Requirements 10.x, 11.1 to 11.9, 6.3, 6.4, 8.10)."""

from __future__ import annotations

import copy
import json
from types import SimpleNamespace

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from ghostproof.engine import canonical, evidence, report as rp
from ghostproof.engine.classify import OUTCOMES
from ghostproof.engine.evidence import CONCLUSIVE
from ghostproof.engine.schema_export import report_schema_text

H = "a" * 64


def result(outcome: str) -> dict:
    inconclusive = outcome not in CONCLUSIVE
    return {"outcome": outcome, "error_code": "x" if inconclusive else None,
            "reason": "why" if inconclusive else None, "detail": {}, "phase_results": []}


def mutant(i: int) -> dict:
    return {"mutant_id": "m1-" + f"{i:064x}", "file": "p.py", "qualified_symbol": "f",
            "location": {"start_line": 1 + i, "start_col_byte": 0, "end_line": 1 + i, "end_col_byte": 1, "operator_index": -1},
            "family": "Boolean_Negation", "original_norm": "a", "replacement_norm": "not a",
            "requirement_ids": ["R-1"], "mutant_source_sha256": H,
            "diff": {"first_line": 1 + i, "original_lines": ["a"], "mutated_lines": ["not a"]}}


def synthetic(weak: list[str], improved: list[str], cc_weak="SURVIVED", cc_improved="KILLED") -> dict:
    n = len(weak)
    ids = [mutant(i)["mutant_id"] for i in range(n)]

    def scen(outs: list[str], cc: str) -> dict:
        mr = {ids[i]: result(outs[i]) for i in range(n)}
        cr = {"CC-1": result(cc)}
        return {"requirements": {"R-1": {
            "claim": ["t::a"],
            "baseline": {"outcome": "PASS", "error_code": None, "reason": None, "detail": {}, "samples": []},
            "mutant_results": mr, "challenge_results": cr, "summary": evidence.summarize(n, mr, cr)}}}

    scenarios = {"weak": scen(weak, cc_weak), "improved": scen(improved, cc_improved)}
    fx = SimpleNamespace(fixture_id="demo", manifest_digest=H, file_digests={"p.py": H})
    payload = {
        "schema_version": "1.0.0", "comparable_inputs": evidence.comparable_inputs(fx, 600, 30),
        "production_code_digest": H, "scenario_test_digests": {"improved": {"t.py": H}, "weak": {"t.py": H}},
        "labels": dict(evidence.LABELS),
        "mutation": {"inventory": [mutant(i) for i in range(n)],
                     "discards": {"counts": {"no_op": 0, "structure_mismatch": 0, "unlocatable_operator": 0}, "records": []}},
        "controlled_challenges": [{"challenge_id": "CC-1", "requirement_id": "R-1", "description": "d",
                                   "source_sha256": H, "diff": None}],
        "scenarios": {"improved": scenarios["improved"], "weak": scenarios["weak"]},
        "comparisons": evidence.comparisons({"R-1": ids}, scenarios),
    }
    meta = {"run_id": "r", "evidence_source": "live", "run_status": "completed", "failure": None,
            "started_at": "t0", "finished_at": "t1", "durations": {},
            "provenance": {"evaluated_source_revision": "x", "python_version": "3.12.0", "os": "o",
                           "environment_label": "local", "deployment": {}},
            "diagnostics": {}, "cleanup_failures": []}
    return rp.build_report(payload, meta)


OUT = st.sampled_from(OUTCOMES)
FAST = settings(max_examples=120, deadline=None, suppress_health_check=[HealthCheck.too_slow])


@st.composite
def outcome_pairs(draw):
    n = draw(st.integers(0, 6))
    return draw(st.lists(OUT, min_size=n, max_size=n)), draw(st.lists(OUT, min_size=n, max_size=n))


# --- Properties 22, 23, 24, 15 ---------------------------------------------------------------
@FAST
@given(outcome_pairs(), OUT, OUT)
def test_property22_23_adequacy_and_count_invariant(pair, cc_w, cc_i):
    w, i = pair
    rep = synthetic(w, i, cc_w, cc_i)
    rp.validate_report(rep)
    for name, outs in (("weak", w), ("improved", i)):
        s = rep["evidence_payload"]["scenarios"][name]["requirements"]["R-1"]["summary"]
        assert s["planned_mutants"] == len(outs) == sum(s["counts"].values())
        assert set(s["counts"]) == set(OUTCOMES)
        k, sv = outs.count("KILLED"), outs.count("SURVIVED")
        assert s["adequacy"] == ({"killed": k, "conclusive": k + sv} if k + sv else "N/A")
        # Property 15: the Controlled_Challenge never enters counts or adequacy
        assert s["counts"] == {o: outs.count(o) for o in OUTCOMES}


@FAST
@given(outcome_pairs(), OUT, OUT)
def test_property24_round_trip_is_byte_identical(pair, cc_w, cc_i):
    rep = synthetic(*pair, cc_w, cc_i)
    data = rp.serialize(rep)
    parsed = rp.parse_report(data)
    assert parsed == rep and rp.serialize(parsed) == data
    assert data == canonical.encode(rep)


def test_challenge_outcome_does_not_change_adequacy_or_counts():
    a, b = synthetic(["SURVIVED", "KILLED"], ["KILLED", "KILLED"], "SURVIVED", "KILLED"), \
        synthetic(["SURVIVED", "KILLED"], ["KILLED", "KILLED"], "TIMEOUT", "NOT_RUN")
    for sc in ("weak", "improved"):
        sa = a["evidence_payload"]["scenarios"][sc]["requirements"]["R-1"]["summary"]
        sb = b["evidence_payload"]["scenarios"][sc]["requirements"]["R-1"]["summary"]
        assert sa["counts"] == sb["counts"] and sa["adequacy"] == sb["adequacy"]
    assert b["evidence_payload"]["scenarios"]["weak"]["requirements"]["R-1"]["summary"]["incomplete_analysis"] is True


def test_comparison_lists_are_computed_from_results():
    rep = synthetic(["SURVIVED", "KILLED", "SURVIVED"], ["KILLED", "SURVIVED", "SURVIVED"])
    c = rep["evidence_payload"]["comparisons"]["R-1"]
    ids = [m["mutant_id"] for m in rep["evidence_payload"]["mutation"]["inventory"]]
    assert c == {"weak_survived_improved_killed": [ids[0]], "weak_killed_improved_survived": [ids[1]],
                 "improved_survived": [ids[1], ids[2]]}


def test_summary_edge_cases():
    s = evidence.summarize(2, {"a": result("NOT_RUN"), "b": result("EMPTY_CLAIM")}, {})
    assert s["adequacy"] == "N/A" and s["incomplete_analysis"] is True
    assert evidence.summarize(0, {}, {})["incomplete_analysis"] is False


# --- strict parsing (Property 25) ------------------------------------------------------------------
def rehash(rep: dict) -> dict:
    rep["evidence_hash"] = rp.evidence_hash(rep["evidence_payload"])
    return rep


@pytest.fixture(scope="module")
def good():
    return synthetic(["SURVIVED", "KILLED"], ["KILLED", "KILLED"])


def edit(good, fn, *, fix_hash=True):
    r = copy.deepcopy(good)
    fn(r)
    return rehash(r) if fix_hash else r


def parse_fail(rep: dict, code: str | None = None, path: str | None = None):
    with pytest.raises(rp.ReportError) as e:
        rp.parse_report(canonical.encode(rep))
    if code:
        assert e.value.code == code
    if path:
        assert e.value.path == path
    return e.value


def test_edited_payload_without_rehash_is_a_hash_mismatch(good):
    r = edit(good, lambda r: r["evidence_payload"]["labels"].update(survivor="not detected by the claimed tests"), fix_hash=False)
    rp.parse_report(canonical.encode(r))  # unchanged value is fine
    r["evidence_payload"]["production_code_digest"] = "b" * 64
    e = parse_fail(r, "evidence_hash_mismatch", "/evidence_hash")
    assert "SHA-256" in e.reason


@pytest.mark.parametrize("fn,path,reason", [
    (lambda r: r.update(extra=1), "/extra", "unknown field"),
    (lambda r: r.pop("run_metadata"), "/run_metadata", "missing required field"),
    (lambda r: r["evidence_payload"].update(x=1), "/evidence_payload/x", "unknown field"),
    (lambda r: r["evidence_payload"].pop("comparisons"), "/evidence_payload/comparisons", "missing required field"),
    (lambda r: r["evidence_payload"]["scenarios"]["weak"].update(x=1), "/evidence_payload/scenarios/weak/x", "unknown field"),
    (lambda r: r["evidence_payload"]["mutation"]["inventory"][0].pop("diff"), "/evidence_payload/mutation/inventory/0/diff", "missing"),
    (lambda r: r["evidence_payload"]["mutation"]["inventory"][0].update(mutant_id="m1-xyz"),
     "/evidence_payload/mutation/inventory/0/mutant_id", "pattern"),
    (lambda r: r["evidence_payload"]["scenarios"]["weak"]["requirements"]["R-1"]["summary"]["counts"].pop("KILLED"),
     "/evidence_payload/scenarios/weak/requirements/R-1/summary/counts/KILLED", "missing"),
    (lambda r: r["run_metadata"].update(evidence_source="elsewhere"), "/run_metadata/evidence_source", "one of"),
    (lambda r: r.update(limitations_statement="changed"), "/limitations_statement", "fixed value"),
    (lambda r: r["evidence_payload"]["labels"].update(survivor="x"), "/evidence_payload/labels/survivor", "fixed value"),
    (lambda r: r["evidence_payload"]["scenarios"]["weak"]["requirements"]["R-1"]["summary"].update(planned_mutants="2"),
     "/evidence_payload/scenarios/weak/requirements/R-1/summary/planned_mutants", "integer"),
])
def test_property25_unknown_missing_and_wrong_typed_fields(good, fn, path, reason):
    e = parse_fail(edit(good, fn), "invalid_report")
    assert e.path == path and reason in e.reason


@pytest.mark.parametrize("fn,path", [
    (lambda r: r["evidence_payload"]["scenarios"]["weak"]["requirements"]["R-1"]["summary"]["counts"].update(KILLED=5),
     "/evidence_payload/scenarios/weak/requirements/R-1/summary/counts"),
    (lambda r: r["evidence_payload"]["scenarios"]["weak"]["requirements"]["R-1"]["summary"].update(adequacy="N/A"),
     "/evidence_payload/scenarios/weak/requirements/R-1/summary/adequacy"),
    (lambda r: r["evidence_payload"]["scenarios"]["weak"]["requirements"]["R-1"]["summary"].update(incomplete_analysis=True),
     "/evidence_payload/scenarios/weak/requirements/R-1/summary/incomplete_analysis"),
    (lambda r: r["evidence_payload"]["scenarios"]["weak"]["requirements"]["R-1"]["mutant_results"].popitem(),
     "/evidence_payload/scenarios/weak/requirements/R-1/mutant_results"),
    (lambda r: r["evidence_payload"]["mutation"]["inventory"].reverse(), "/evidence_payload/mutation/inventory"),
    (lambda r: r["evidence_payload"]["comparisons"]["R-1"]["improved_survived"].append("m1-" + "0" * 64),
     "/evidence_payload/comparisons"),
    (lambda r: r["evidence_payload"]["scenarios"]["weak"]["requirements"]["R-1"]["claim"].append("0::z"),
     "/evidence_payload/scenarios/weak/requirements/R-1/claim"),
    (lambda r: r["evidence_payload"]["mutation"]["discards"]["counts"].update(no_op=3),
     "/evidence_payload/mutation/discards/counts"),
])
def test_accounting_invariants_name_the_field_path(good, fn, path):
    e = parse_fail(edit(good, fn), "invariant_violation")
    assert e.path == path


def test_inconclusive_result_requires_a_reason(good):
    def fn(r):
        res = next(iter(r["evidence_payload"]["scenarios"]["weak"]["requirements"]["R-1"]["mutant_results"].values()))
        res.update(outcome="TIMEOUT", reason=None)
    with pytest.raises(rp.ReportError) as e:
        rp.parse_report(canonical.encode(edit(good, fn)))
    assert e.value.path.endswith("/reason") or e.value.code == "invariant_violation"


def test_empty_claim_requires_empty_claim_results():
    w = synthetic(["SURVIVED"], ["KILLED"])
    r = copy.deepcopy(w)
    ev = r["evidence_payload"]["scenarios"]["weak"]["requirements"]["R-1"]
    ev["claim"], ev["baseline"]["outcome"] = [], "EMPTY_CLAIM"
    parse_fail(rehash(r), "invariant_violation")


def test_unsupported_schema_major_is_rejected(good):
    parse_fail(edit(good, lambda r: r["evidence_payload"].update(schema_version="2.0.0")), "unsupported_schema")


@pytest.mark.parametrize("data,code", [
    (b'{"a":1,"a":2}', "malformed_report"),
    (b"\xef\xbb\xbf{}", "malformed_report"),
    (b"{", "malformed_report"),
    (b'{"evidence_hash":1.5}', "malformed_report"),
])
def test_syntax_level_rejections(data, code):
    with pytest.raises(rp.ReportError) as e:
        rp.parse_report(data)
    assert e.value.code == code


def test_duplicate_key_inside_nested_object_is_rejected(good):
    data = canonical.encode(good).replace(b'"labels":{', b'"labels":{"survivor":"x",', 1)
    with pytest.raises(rp.ReportError, match="duplicate"):
        rp.parse_report(data)


def test_serialize_enforces_size_cap(good):
    with pytest.raises(rp.ReportError) as e:
        rp.serialize(good, cap=100)
    assert e.value.code == "report_too_large"


def test_serialize_refuses_invalid_reports(good):
    r = edit(good, lambda r: r["evidence_payload"].update(x=1), fix_hash=False)
    with pytest.raises(rp.ReportError):
        rp.serialize(r)


# --- comparison --------------------------------------------------------------------------------------
def test_compare_identical_ignores_run_metadata(good):
    other = copy.deepcopy(good)
    other["run_metadata"].update(run_id="other", evidence_source="recorded", started_at="x")
    assert rp.compare_reports(good, other) == ("identical", [])


def test_compare_different_lists_paths(good):
    other = edit(good, lambda r: r["evidence_payload"]["scenarios"]["weak"]["requirements"]["R-1"]["mutant_results"]
                 .update({k: result("SURVIVED") for k in list(r["evidence_payload"]["scenarios"]["weak"]["requirements"]["R-1"]["mutant_results"])}))
    v, paths = rp.compare_reports(good, other)
    assert v == "different" and any("mutant_results" in p for p in paths)


def test_compare_not_comparable_when_inputs_differ(good):
    other = edit(good, lambda r: r["evidence_payload"]["comparable_inputs"].update(engine_version="9.9.9"))
    v, paths = rp.compare_reports(good, other)
    assert v == "not comparable" and paths == ["/evidence_payload/comparable_inputs/engine_version"]


# --- generated contract ---------------------------------------------------------------------------------
def test_committed_json_schema_is_not_stale():
    from pathlib import Path
    committed = (Path(__file__).resolve().parents[2] / "contracts" / "report.schema.json").read_text(encoding="utf-8")
    assert committed == report_schema_text()
    json.loads(committed)


# --- real Report: normalization and structure (Property 27, Property 15) ------------------------------------
def test_real_report_has_no_host_paths_or_temp_names(real_report):
    import sys
    blob = rp.serialize(real_report).decode("utf-8")
    for needle in ("/var/folders", "/tmp/", "gp-", "/Users/", sys.executable, "site-packages"):
        assert needle not in blob, needle
    argv = real_report["evidence_payload"]["comparable_inputs"]["pytest_argv_template"]
    assert argv[0] == "<PYTHON>" and any("<DISPOSABLE>" in a for a in argv)
    env = real_report["evidence_payload"]["comparable_inputs"]["execution_config"]["environment"]
    assert all("<DISPOSABLE>" in v or "/" not in v or v == "/usr/bin:/bin" for v in env.values())


def test_real_report_keeps_challenge_separate_and_labeled(real_report):
    p = real_report["evidence_payload"]
    assert p["labels"]["controlled_challenge"] == "predeclared controlled challenge"
    assert [c["challenge_id"] for c in p["controlled_challenges"]] == ["CC-1"]
    for sc in p["scenarios"].values():
        for ev in sc["requirements"].values():
            assert sum(ev["summary"]["counts"].values()) == ev["summary"]["planned_mutants"]
    assert "coverage" not in json.dumps(p).lower().replace("line-coverage", "")  # no line-coverage figure
