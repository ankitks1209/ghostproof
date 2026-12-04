"""Requirement 21 acceptance targets, asserted against the official runner's measured Report.

Written after the human froze CC-1 (docs/fixtures/payment_retry.md, Requirement 6.7). The targets are not
tuned to: the inventory is the unmodified output of the mutation engine and nothing is filtered. If a
target is missed, the Fixture is revised through human review. The Report is never altered."""

from __future__ import annotations

import pytest

from ghostproof.engine.mutation import generate
from ghostproof.engine.registry import FixtureRegistry


def reqs(rep, scenario):
    return rep["evidence_payload"]["scenarios"][scenario]["requirements"]


def test_21_1_baseline_pass_for_every_non_empty_claim_in_both_scenarios(real_report):
    for sc in ("weak", "improved"):
        for r, ev in reqs(real_report, sc).items():
            assert ev["claim"], (sc, r)
            assert ev["baseline"]["outcome"] == "PASS", (sc, r, ev["baseline"])
            assert len(ev["baseline"]["samples"]) == 2


def test_21_2_a_generated_mutant_survives_weak_and_is_killed_by_improved(real_report):
    pairs = [m for r in real_report["evidence_payload"]["comparisons"].values() for m in r["weak_survived_improved_killed"]]
    assert pairs, "no generated Mutant is SURVIVED in weak and KILLED in improved"
    for r, ev in reqs(real_report, "weak").items():
        for m in real_report["evidence_payload"]["comparisons"][r]["weak_survived_improved_killed"]:
            assert ev["mutant_results"][m]["outcome"] == "SURVIVED"
            assert reqs(real_report, "improved")[r]["mutant_results"][m]["outcome"] == "KILLED"


def test_21_3_cc1_survives_weak_and_is_killed_by_improved(real_report):
    r = "PAY-003"
    assert reqs(real_report, "weak")[r]["challenge_results"]["CC-1"]["outcome"] == "SURVIVED"
    assert reqs(real_report, "improved")[r]["challenge_results"]["CC-1"]["outcome"] == "KILLED"


def test_no_tuning_inventory_is_the_unfiltered_mutation_output(real_report):
    inv = generate(FixtureRegistry().load_all()[0]["payment_retry"])
    assert [m["mutant_id"] for m in real_report["evidence_payload"]["mutation"]["inventory"]] == [m.mutant_id for m in inv.mutants]
    assert real_report["evidence_payload"]["mutation"]["discards"]["counts"] == inv.discard_counts


def test_no_unfavourable_outcome_is_dropped(real_report):
    """Every planned mutant has a result in both Scenarios, including survivors in the improved suite and kills in the weak one."""
    inv_ids = {m["mutant_id"]: m["requirement_ids"] for m in real_report["evidence_payload"]["mutation"]["inventory"]}
    for sc in ("weak", "improved"):
        for r, ev in reqs(real_report, sc).items():
            assert set(ev["mutant_results"]) == {i for i, rs in inv_ids.items() if r in rs}
            assert sum(ev["summary"]["counts"].values()) == ev["summary"]["planned_mutants"]


def test_cc1_is_reported_separately_from_generated_counts(real_report):
    for sc in ("weak", "improved"):
        for ev in reqs(real_report, sc).values():
            assert "CC-1" not in ev["mutant_results"]
            assert sum(ev["summary"]["counts"].values()) == len(ev["mutant_results"])
