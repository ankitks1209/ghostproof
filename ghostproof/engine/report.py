"""Report model, Report_Serializer and strict parser (Requirements 11.1 to 11.8, 10.4 to 10.12).

A Report is a plain dict:
    {"evidence_hash", "limitations_statement", "evidence_payload", "run_metadata"}
The schema below is the single source of truth. ``contracts/report.schema.json`` is generated from it
by ``scripts/export_report_schema.py`` and a test fails when the committed file is stale."""

from __future__ import annotations

import hashlib
import re
from typing import Any

from ghostproof.engine import canonical, config
from ghostproof.engine.classify import BASELINE_OUTCOMES, OUTCOMES
from ghostproof.engine.evidence import CONCLUSIVE, LABELS, LIMITATIONS_STATEMENT

HEX64 = r"^[0-9a-f]{64}$"
MUTANT_ID = r"^m1-[0-9a-f]{64}$"
SUPPORTED_SCHEMA_MAJOR = 1


class ReportError(ValueError):
    """Names the field path and the reason. ``code`` is a stable error code."""

    def __init__(self, path: str, reason: str, code: str = "invalid_report") -> None:
        super().__init__(f"{path or '<root>'}: {reason}")
        self.path, self.reason, self.code = path, reason, code


# --- schema DSL ----------------------------------------------------------------------------
def obj(**keys: Any) -> tuple:
    return ("obj", keys)


def mapping(key_pattern: str | None, value: Any) -> tuple:
    return ("map", key_pattern, value)


def lst(item: Any) -> tuple:
    return ("list", item)


def string(pattern: str | None = None) -> tuple:
    return ("str", pattern)


def enum(*values: str) -> tuple:
    return ("enum", tuple(values))


INT = ("int",)
BOOL = ("bool",)
ANY = ("any",)
ANYOBJ = ("anyobj",)


def either(*options: Any) -> tuple:
    return ("or", options)


NULL = ("null",)
PHASE = obj(node_id=string(), collection=enum("passed", "error"), setup=enum("passed", "error", "skipped", "none"),
            call=enum("passed", "failed", "skipped", "xfailed", "xpassed", "none"),
            teardown=enum("passed", "error", "none"), error_code=either(string(), NULL))
RESULT = obj(outcome=enum(*OUTCOMES), error_code=either(string(), NULL), reason=either(string(), NULL),
             detail=ANYOBJ, phase_results=lst(PHASE))
LOCATION = obj(start_line=INT, start_col_byte=INT, end_line=INT, end_col_byte=INT, operator_index=INT)
DIFF = obj(first_line=INT, original_lines=lst(string()), mutated_lines=lst(string()))
MUTANT = obj(mutant_id=string(MUTANT_ID), file=string(), qualified_symbol=string(), location=LOCATION,
             family=enum("Comparison_Replacement", "Boolean_Connector_Replacement", "Boolean_Negation"),
             original_norm=string(), replacement_norm=string(), requirement_ids=lst(string()),
             mutant_source_sha256=string(HEX64), diff=DIFF)
CHALLENGE = obj(challenge_id=string(), requirement_id=string(), description=string(),
                source_sha256=either(string(HEX64), NULL), diff=either(DIFF, NULL))
SUMMARY = obj(planned_mutants=INT, counts=obj(**{o: INT for o in OUTCOMES}),
              adequacy=either(obj(killed=INT, conclusive=INT), ("const", "N/A")), incomplete_analysis=BOOL)
REQ_EVIDENCE = obj(
    claim=lst(string()),
    baseline=obj(outcome=enum(*BASELINE_OUTCOMES), error_code=either(string(), NULL), reason=either(string(), NULL),
                 detail=ANYOBJ, samples=lst(obj(status=string(), phase_results=lst(PHASE)))),
    mutant_results=mapping(MUTANT_ID, RESULT), challenge_results=mapping(None, RESULT), summary=SUMMARY)
SCENARIO = obj(requirements=mapping(None, REQ_EVIDENCE))
DIGESTS = mapping(None, string(HEX64))
PAYLOAD = obj(
    schema_version=string(r"^[0-9]+\.[0-9]+\.[0-9]+$"),
    comparable_inputs=obj(
        engine_version=string(), schema_version=string(), fixture_id=string(), manifest_digest=string(HEX64),
        file_digests=DIGESTS, operator_config=ANYOBJ, pytest_argv_template=lst(string()),
        execution_config=ANYOBJ, runtime_versions=mapping(None, string())),
    production_code_digest=string(HEX64),
    scenario_test_digests=obj(improved=DIGESTS, weak=DIGESTS),
    labels=obj(**{k: ("const", v) for k, v in LABELS.items()}),
    mutation=obj(inventory=lst(MUTANT),
                 discards=obj(counts=obj(no_op=INT, structure_mismatch=INT, unlocatable_operator=INT),
                              records=lst(ANYOBJ))),
    controlled_challenges=lst(CHALLENGE),
    scenarios=obj(improved=SCENARIO, weak=SCENARIO),
    comparisons=mapping(None, obj(weak_survived_improved_killed=lst(string()),
                                  weak_killed_improved_survived=lst(string()), improved_survived=lst(string()))),
)
RUN_METADATA = obj(
    run_id=string(), evidence_source=enum("live", "recorded"), run_status=enum("completed", "failed"),
    failure=either(string(), NULL), started_at=string(), finished_at=string(), durations=ANYOBJ,
    provenance=obj(evaluated_source_revision=string(), python_version=string(), os=string(),
                   environment_label=string(), deployment=ANYOBJ),
    diagnostics=ANYOBJ, cleanup_failures=lst(ANYOBJ))
REPORT = obj(evidence_hash=string(HEX64), limitations_statement=("const", LIMITATIONS_STATEMENT),
             evidence_payload=PAYLOAD, run_metadata=RUN_METADATA)


def _p(parent: str, key: Any) -> str:
    return parent + "/" + str(key).replace("~", "~0").replace("/", "~1")


def _validate(v: Any, sch: tuple, path: str) -> None:
    kind = sch[0]
    if kind == "obj":
        if not isinstance(v, dict):
            raise ReportError(path, "expected an object")
        for k in sch[1]:
            if k not in v:
                raise ReportError(_p(path, k), "missing required field")
        for k in v:
            if k not in sch[1]:
                raise ReportError(_p(path, k), "unknown field")
        for k, sub in sch[1].items():
            _validate(v[k], sub, _p(path, k))
    elif kind == "map":
        if not isinstance(v, dict):
            raise ReportError(path, "expected an object")
        for k, item in v.items():
            if sch[1] is not None and not re.match(sch[1], k):
                raise ReportError(_p(path, k), "key does not match the required pattern")
            _validate(item, sch[2], _p(path, k))
    elif kind == "list":
        if not isinstance(v, list):
            raise ReportError(path, "expected a list")
        for i, item in enumerate(v):
            _validate(item, sch[1], _p(path, i))
    elif kind == "str":
        if not isinstance(v, str):
            raise ReportError(path, "expected a string")
        if sch[1] is not None and not re.match(sch[1], v):
            raise ReportError(path, "does not match the required pattern")
    elif kind == "enum":
        if v not in sch[1] or not isinstance(v, str):
            raise ReportError(path, f"must be one of {', '.join(sch[1])}")
    elif kind == "int":
        if isinstance(v, bool) or not isinstance(v, int):
            raise ReportError(path, "expected an integer")
    elif kind == "bool":
        if not isinstance(v, bool):
            raise ReportError(path, "expected a boolean")
    elif kind == "null":
        if v is not None:
            raise ReportError(path, "expected null")
    elif kind == "const":
        if v != sch[1]:
            raise ReportError(path, "does not equal the fixed value")
    elif kind == "anyobj":
        if not isinstance(v, dict):
            raise ReportError(path, "expected an object")
    elif kind == "any":
        pass
    elif kind == "or":
        last: ReportError | None = None
        for opt in sch[1]:
            try:
                _validate(v, opt, path)
                return
            except ReportError as exc:
                last = exc
        raise ReportError(path, last.reason if last else "no alternative matched")
    else:  # pragma: no cover
        raise AssertionError(kind)


# --- hashing and serialization -------------------------------------------------------------
def evidence_hash(payload: dict) -> str:
    return hashlib.sha256(canonical.encode(payload)).hexdigest()


def build_report(payload: dict, run_metadata: dict) -> dict:
    return {"evidence_hash": evidence_hash(payload), "limitations_statement": LIMITATIONS_STATEMENT,
            "evidence_payload": payload, "run_metadata": run_metadata}


def serialize(report: dict, *, cap: int = config.REPORT_CAP_BYTES) -> bytes:
    """Validate invariants, then encode as Canonical_JSON. Raises ReportError (report_too_large)."""
    validate_report(report)
    data = canonical.encode(report)
    if len(data) > cap:
        raise ReportError("", f"report is {len(data)} bytes, over the {cap} byte limit", "report_too_large")
    return data


def parse_report(data: bytes) -> dict:
    """Strict parse: Canonical_JSON syntax, schema, Evidence_Hash, then all invariants."""
    try:
        report = canonical.decode(data)
    except canonical.CanonicalError as exc:
        raise ReportError(exc.location, exc.reason, "malformed_report") from None
    validate_report(report)
    return report


def validate_report(report: Any) -> None:
    _validate(report, REPORT, "")
    payload = report["evidence_payload"]
    major = int(payload["schema_version"].split(".")[0])
    if major != SUPPORTED_SCHEMA_MAJOR:
        raise ReportError("/evidence_payload/schema_version", f"unsupported schema major version {major}", "unsupported_schema")
    if evidence_hash(payload) != report["evidence_hash"]:
        raise ReportError("/evidence_hash", "does not equal the SHA-256 of the Canonical_JSON Evidence_Payload",
                          "evidence_hash_mismatch")
    _invariants(payload)


# --- invariants ----------------------------------------------------------------------------
def _inv(path: str, ok: bool, reason: str) -> None:
    if not ok:
        raise ReportError(path, reason, "invariant_violation")


def _mutant_key(m: dict) -> tuple:
    loc = m["location"]
    return (m["file"], loc["start_line"], loc["start_col_byte"], loc["end_line"], loc["end_col_byte"],
            loc["operator_index"], m["family"], m["replacement_norm"])


def _invariants(payload: dict) -> None:
    base = "/evidence_payload"
    inv = payload["mutation"]["inventory"]
    keys = [_mutant_key(m) for m in inv]
    _inv(f"{base}/mutation/inventory", keys == sorted(keys), "inventory is not in the documented order")
    ids = [m["mutant_id"] for m in inv]
    _inv(f"{base}/mutation/inventory", len(ids) == len(set(ids)), "duplicate mutant_id")
    for i, m in enumerate(inv):
        _inv(f"{base}/mutation/inventory/{i}/requirement_ids", m["requirement_ids"] == sorted(set(m["requirement_ids"])),
             "requirement_ids must be sorted and unique")

    d = payload["mutation"]["discards"]
    tally = {"no_op": 0, "structure_mismatch": 0, "unlocatable_operator": 0}
    for i, rec in enumerate(d["records"]):
        reason = rec.get("reason")
        _inv(f"{base}/mutation/discards/records/{i}/reason", reason in tally, "unknown discard reason")
        tally[reason] += 1
    _inv(f"{base}/mutation/discards/counts", d["counts"] == tally, "counts do not equal the discard records")

    challenges = {c["challenge_id"]: c for c in payload["controlled_challenges"]}
    _inv(f"{base}/controlled_challenges", len(challenges) == len(payload["controlled_challenges"]), "duplicate challenge_id")

    scen = payload["scenarios"]
    reqs = sorted(scen["weak"]["requirements"])
    _inv(f"{base}/scenarios", reqs == sorted(scen["improved"]["requirements"]),
         "weak and improved must cover the same requirements")
    mutants_by_req: dict[str, list[str]] = {r: [] for r in reqs}
    for m in inv:
        for r in m["requirement_ids"]:
            _inv(f"{base}/mutation/inventory", r in mutants_by_req, f"mutant references undeclared requirement {r}")
            mutants_by_req[r].append(m["mutant_id"])

    for sname in ("weak", "improved"):
        for r in reqs:
            p = f"{base}/scenarios/{sname}/requirements/{r}"
            ev = scen[sname]["requirements"][r]
            claim = ev["claim"]
            _inv(f"{p}/claim", claim == sorted(set(claim)), "claim must be sorted and unique")
            mr, cr = ev["mutant_results"], ev["challenge_results"]
            _inv(f"{p}/mutant_results", sorted(mr) == sorted(mutants_by_req[r]),
                 "keys must equal the planned mutants associated with the requirement")
            want_ch = sorted(c["challenge_id"] for c in challenges.values() if c["requirement_id"] == r)
            _inv(f"{p}/challenge_results", sorted(cr) == want_ch, "keys must equal the challenges targeting the requirement")
            for k, res in [*mr.items(), *cr.items()]:
                kind = "mutant_results" if k in mr else "challenge_results"
                if res["outcome"] not in CONCLUSIVE:
                    _inv(f"{p}/{kind}/{k}/reason", res["reason"] is not None, "inconclusive result needs a reason")
            b = ev["baseline"]["outcome"]
            _inv(f"{p}/baseline", (b == "EMPTY_CLAIM") == (len(claim) == 0), "EMPTY_CLAIM baseline must match an empty claim")
            if b == "EMPTY_CLAIM":
                _inv(f"{p}", all(x["outcome"] == "EMPTY_CLAIM" for x in [*mr.values(), *cr.values()]),
                     "empty claim implies every result is EMPTY_CLAIM")
            if b in ("BASELINE_FAILED", "UNSTABLE_BASELINE"):
                _inv(f"{p}", all(x["outcome"] == "NOT_RUN" for x in [*mr.values(), *cr.values()]),
                     "a failed or unstable baseline implies every result is NOT_RUN")
            counts = {o: 0 for o in OUTCOMES}
            for res in mr.values():
                counts[res["outcome"]] += 1
            s = ev["summary"]
            _inv(f"{p}/summary/counts", s["counts"] == counts, "counts do not equal the tally of mutant_results")
            _inv(f"{p}/summary/planned_mutants", s["planned_mutants"] == len(mutants_by_req[r]) == sum(counts.values()),
                 "planned_mutants must equal the associated mutants and the sum of counts")
            conclusive = counts["KILLED"] + counts["SURVIVED"]
            want_adequacy = {"killed": counts["KILLED"], "conclusive": conclusive} if conclusive else "N/A"
            _inv(f"{p}/summary/adequacy", s["adequacy"] == want_adequacy, "adequacy does not match the counts")
            incomplete = any(x["outcome"] not in CONCLUSIVE for x in [*mr.values(), *cr.values()])
            _inv(f"{p}/summary/incomplete_analysis", s["incomplete_analysis"] is incomplete,
                 "incomplete_analysis must be true exactly when a result is inconclusive")
    for c in challenges.values():
        _inv(f"{base}/controlled_challenges", c["requirement_id"] in reqs, "challenge targets an unknown requirement")

    from ghostproof.engine.evidence import comparisons
    want = comparisons(mutants_by_req, {s: scen[s] for s in ("weak", "improved")})
    _inv(f"{base}/comparisons", payload["comparisons"] == want, "comparisons do not match the results")


# --- comparison ----------------------------------------------------------------------------
def diff_paths(a: Any, b: Any, path: str = "") -> list[str]:
    if isinstance(a, dict) and isinstance(b, dict):
        out: list[str] = []
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(_p(path, k))
            else:
                out += diff_paths(a[k], b[k], _p(path, k))
        return out
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return [path or "/"]
        out = []
        for i, (x, y) in enumerate(zip(a, b)):
            out += diff_paths(x, y, _p(path, i))
        return out
    return [] if (a == b and type(a) is type(b)) else [path or "/"]


def compare_reports(a: dict, b: dict) -> tuple[str, list[str]]:
    """('identical' | 'different' | 'not comparable', differing paths). Run_Metadata is ignored."""
    pa, pb = a["evidence_payload"], b["evidence_payload"]
    ci = diff_paths(pa["comparable_inputs"], pb["comparable_inputs"], "/evidence_payload/comparable_inputs")
    if ci:
        return "not comparable", ci
    paths = diff_paths(pa, pb, "/evidence_payload")
    return ("different", paths) if paths else ("identical", [])
