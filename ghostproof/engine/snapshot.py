"""Fixture_Snapshot: exact fixture text next to a Report, verified by digest comparison (K1, Requirements 18.12 to 18.15).

A verified snapshot shows consistency with the digests recorded in the Report. It does not establish authenticity.
"""

from __future__ import annotations

import re
from typing import Any

from ghostproof.engine import canonical
from ghostproof.engine.digests import file_digest, production_code_digest
from ghostproof.engine.manifest import MANIFEST_PATH, ManifestError, parse_manifest

SNAPSHOT_VERSION = 1
_FIELDS = ("snapshot_version", "fixture_id", "evaluated_source_revision", "manifest_digest",
           "production_code_digest", "file_digests", "files")


def build_snapshot(fixture: Any, evaluated_source_revision: str) -> dict:
    """Snapshot of a registry Fixture: exact UTF-8 text of the manifest and every Allowed_File."""
    files = {MANIFEST_PATH: fixture.manifest_bytes.decode("utf-8")}
    for p in fixture.manifest.allowed_files:
        if p != MANIFEST_PATH:
            files[p] = fixture.read(p).decode("utf-8")
    return {
        "snapshot_version": SNAPSHOT_VERSION,
        "fixture_id": fixture.fixture_id,
        "evaluated_source_revision": evaluated_source_revision,
        "manifest_digest": fixture.manifest_digest,
        "production_code_digest": fixture.production_code_digest,
        "file_digests": {k: fixture.file_digests[k] for k in sorted(fixture.file_digests)},
        "files": {k: files[k] for k in sorted(files)},
    }


def serialize_snapshot(snapshot: dict) -> bytes:
    return canonical.encode(snapshot)


def _safe_path(p: str) -> bool:
    return bool(p) and not p.startswith("/") and "\\" not in p and "\x00" not in p and not re.match(r"^[A-Za-z]:", p) \
        and all(part not in ("", ".", "..") for part in p.split("/"))


def verify_snapshot(data: bytes, report: dict) -> list[str]:
    """Return the failed checks (an empty list means verified fixture context). Never raises.

    Revision equality is necessary but not sufficient: every digest check below also has to pass."""
    try:
        snap = canonical.decode(data)
    except canonical.CanonicalError as exc:
        return [f"snapshot is not strict JSON: {exc}"]
    problems: list[str] = []
    if not isinstance(snap, dict) or set(snap) != set(_FIELDS):
        return ["snapshot fields are not exactly " + ", ".join(_FIELDS)]
    if snap["snapshot_version"] != SNAPSHOT_VERSION:
        problems.append("unsupported snapshot_version")
    files, declared = snap["files"], snap["file_digests"]
    if not isinstance(files, dict) or not isinstance(declared, dict) or not all(isinstance(v, str) for v in files.values()):
        return problems + ["files and file_digests must be objects of strings"]
    payload, meta = report["evidence_payload"], report["run_metadata"]
    ci = payload["comparable_inputs"]
    if snap["fixture_id"] != ci["fixture_id"]:
        problems.append("fixture_id differs from the Report")
    if snap["evaluated_source_revision"] != meta["provenance"]["evaluated_source_revision"]:
        problems.append("evaluated_source_revision differs from the Report")
    bad_paths = sorted(p for p in files if not _safe_path(p))
    if bad_paths:
        problems.append("invalid paths: " + ", ".join(bad_paths))
    if any("\ufffd" in v for v in files.values()):
        problems.append("text contains a replacement character")
    if MANIFEST_PATH not in files:
        return problems + ["manifest text is missing"]
    manifest_bytes = files[MANIFEST_PATH].encode("utf-8", "strict") if "\ud800" not in files[MANIFEST_PATH] else b""
    try:
        manifest = parse_manifest(manifest_bytes)
    except ManifestError as exc:
        return problems + [f"snapshot manifest is invalid: {exc}"]
    if set(files) != set(manifest.allowed_files):
        extra, missing = sorted(set(files) - set(manifest.allowed_files)), sorted(set(manifest.allowed_files) - set(files))
        problems.append(f"file set differs from Allowed_Files (unexpected: {extra}, missing: {missing})")
    try:
        recomputed = {p: file_digest(v.encode("utf-8")) for p, v in files.items() if p != MANIFEST_PATH}
    except UnicodeEncodeError:
        return problems + ["text is not valid Unicode"]
    if file_digest(manifest_bytes) != ci["manifest_digest"] or snap["manifest_digest"] != ci["manifest_digest"]:
        problems.append("manifest digest differs from the Report")
    if recomputed != ci["file_digests"] or declared != ci["file_digests"]:
        problems.append("file digests differ from the Report")
    prod = {p: recomputed[p] for p in manifest.production_files if p in recomputed}
    prod_digest = production_code_digest(prod)
    if prod_digest != payload["production_code_digest"] or snap["production_code_digest"] != payload["production_code_digest"]:
        problems.append("production-code digest differs from the Report")
    return problems
