"""Tasks 8.3, 8.6: Marker_Collector (Requirements 4.1 to 4.7)."""

from __future__ import annotations

import pytest

from ghostproof.engine import markers
from ghostproof.engine.markers import RunFailure, collect_claims

DECL = {"R-1", "R-2"}
F = "t/test_m.py"


def claims(src: str, declared=DECL, files=None):
    wf = {F: ("import pytest\n" + src).encode(), **(files or {})}
    return collect_claims("weak", wf, (F,), declared)[0]


def fails(src: str, **kw) -> RunFailure:
    with pytest.raises(RunFailure) as e:
        claims(src, **kw)
    return e.value


def test_claims_are_sorted_node_ids_per_requirement():
    c = claims("@pytest.mark.req('R-2')\ndef test_z(): pass\n"
               "@pytest.mark.req('R-1')\ndef test_b(): pass\n"
               "@pytest.mark.req('R-1')\ndef test_a(): pass\n")
    assert c == {"R-1": (f"{F}::test_a", f"{F}::test_b"), "R-2": (f"{F}::test_z",)}


def test_duplicate_identifier_on_one_item_counts_once():
    c = claims("@pytest.mark.req('R-1')\n@pytest.mark.req('R-1')\ndef test_a(): pass\n")
    assert c == {"R-1": (f"{F}::test_a",)}


def test_module_and_class_level_markers_apply_and_several_markers_allowed():
    c = claims("pytestmark = pytest.mark.req('R-1')\n\n"
               "@pytest.mark.req('R-2')\nclass TestC:\n    def test_a(self): pass\n")
    assert c == {"R-1": (f"{F}::TestC::test_a",), "R-2": (f"{F}::TestC::test_a",)}


def test_parametrized_ids_are_distinct_nodes():
    c = claims("@pytest.mark.req('R-1')\n@pytest.mark.parametrize('x', [1, 2])\ndef test_a(x): pass\n")
    assert c == {"R-1": (f"{F}::test_a[1]", f"{F}::test_a[2]")}


def test_unmarked_tests_belong_to_no_claim_and_missing_requirement_is_absent():
    c = claims("def test_free(): pass\n@pytest.mark.req('R-1')\ndef test_a(): pass\n")
    assert c == {"R-1": (f"{F}::test_a",)}  # R-2 has no marker: empty Claim, not a Run failure


def test_no_tests_collected_gives_empty_claims():
    assert claims("x = 1\n") == {}


# --- Property 8 ---------------------------------------------------------------------------------
@pytest.mark.parametrize("mark", ["pytest.mark.req('R-1', 'R-2')", "pytest.mark.req()", "pytest.mark.req(1)",
                                  "pytest.mark.req(id='R-1')", "pytest.mark.req('R-1', extra=2)",
                                  "pytest.mark.req(None)", "pytest.mark.req(['R-1'])"])
def test_malformed_markers_fail_the_run(mark):
    e = fails(f"@{mark}\ndef test_a(): pass\n")
    assert (e.error_code, e.reason) == ("malformed_requirement_marker", "malformed requirement marker")
    assert e.detail["node_id"] == f"{F}::test_a"


def test_undeclared_marker_fails_the_run_naming_the_node():
    e = fails("@pytest.mark.req('ZZ-9')\ndef test_a(): pass\n")
    assert (e.error_code, e.reason) == ("undeclared_requirement_marker", "undeclared requirement marker")
    assert e.detail["node_id"] == f"{F}::test_a" and e.detail["requirement_id"] == "ZZ-9"


def test_first_offending_node_in_sorted_order_is_reported():
    e = fails("@pytest.mark.req('ZZ-1')\ndef test_z(): pass\n@pytest.mark.req('ZZ-2')\ndef test_a(): pass\n")
    assert e.detail["node_id"] == f"{F}::test_a"


def test_collection_error_fails_the_run():
    e = fails("import not_a_module_xyz\n\ndef test_a(): pass\n")
    assert (e.error_code, e.reason) == ("baseline_collection_error", "baseline collection error")
    assert e.detail["scenario"] == "weak"


def test_collection_timeout_and_budget(monkeypatch):
    from ghostproof.engine.classify import RunOutput
    from ghostproof.engine.runner import ExecutionRecord
    monkeypatch.setattr(markers.runner, "execute", lambda *a, **k: ExecutionRecord(RunOutput("timeout")))
    with pytest.raises(RunFailure) as e:
        collect_claims("weak", {}, (F,), DECL)
    assert e.value.error_code == "collection_timeout"
    monkeypatch.setattr(markers.runner, "execute", lambda *a, **k: ExecutionRecord(RunOutput("launch_failed")))
    with pytest.raises(RunFailure) as e:
        collect_claims("weak", {}, (F,), DECL)
    assert e.value.error_code == "collection_infrastructure_error"


def test_collection_runs_only_the_scenarios_declared_files():
    other = {"t/test_other.py": b"import pytest\n@pytest.mark.req('R-2')\ndef test_o(): pass\n"}
    assert claims("@pytest.mark.req('R-1')\ndef test_a(): pass\n", files=other) == {"R-1": (f"{F}::test_a",)}


def test_termination_failure_during_collection_fails_the_run_closed(monkeypatch):
    from ghostproof.engine.classify import RunOutput
    from ghostproof.engine.runner import ExecutionRecord
    monkeypatch.setattr(markers.runner, "execute", lambda *a, **k: ExecutionRecord(RunOutput("timeout"), termination_failed=True))
    with pytest.raises(RunFailure) as e:
        collect_claims("weak", {}, (F,), DECL)
    assert e.value.error_code == "termination_failed"
