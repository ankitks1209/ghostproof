"""Generate contracts/report.schema.json from the Report schema in report.py (single source of truth)."""

from __future__ import annotations

import json
from typing import Any

from ghostproof.engine.report import REPORT


def to_json_schema(s: tuple) -> dict[str, Any]:
    kind = s[0]
    if kind == "obj":
        return {"type": "object", "additionalProperties": False, "required": list(s[1]),
                "properties": {k: to_json_schema(v) for k, v in s[1].items()}}
    if kind == "map":
        out: dict[str, Any] = {"type": "object", "additionalProperties": to_json_schema(s[2])}
        if s[1]:
            out["propertyNames"] = {"pattern": s[1]}
        return out
    if kind == "list":
        return {"type": "array", "items": to_json_schema(s[1])}
    if kind == "str":
        return {"type": "string", **({"pattern": s[1]} if s[1] else {})}
    if kind == "enum":
        return {"enum": list(s[1])}
    if kind == "int":
        return {"type": "integer", "minimum": -(2**53 - 1), "maximum": 2**53 - 1}
    if kind == "bool":
        return {"type": "boolean"}
    if kind == "null":
        return {"type": "null"}
    if kind == "const":
        return {"const": s[1]}
    if kind == "anyobj":
        return {"type": "object"}
    if kind == "any":
        return {}
    if kind == "or":
        return {"anyOf": [to_json_schema(o) for o in s[1]]}
    raise AssertionError(kind)


def report_schema_text() -> str:
    doc = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://ghostproof.invalid/contracts/report.schema.json",
        "title": "GhostProof Report (schema_version 1.x)",
        "description": ("Structural contract generated from ghostproof/engine/report.py. The parser also enforces "
                       "the Evidence_Hash and the accounting invariants (see docs/report-contract.md). "
                       "Serialization is Canonical_JSON (docs/canonical-json.md)."),
        **to_json_schema(REPORT),
    }
    return json.dumps(doc, indent=2, ensure_ascii=False, sort_keys=False) + "\n"
