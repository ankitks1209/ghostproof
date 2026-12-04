"""K1: Fixture_Snapshot generation and verification (Requirements 18.12 to 18.15)."""

from __future__ import annotations

import copy
import json

import pytest

from ghostproof.engine import canonical, report as rp
from ghostproof.engine.digests import file_digest, manifest_digest, production_code_digest
from ghostproof.engine.registry import FixtureRegistry
from ghostproof.engine.snapshot import build_snapshot, serialize_snapshot, verify_snapshot

REV = "0" * 40
FX = FixtureRegistry().load_all()[0]["payment_retry"]


@pytest.fixture(scope="module")
def snap():
    return build_snapshot(FX, REV)


def enc(s):
    return serialize_snapshot(s)


def test_valid_snapshot_verifies_and_preserves_exact_text(real_report, snap):
    assert verify_snapshot(enc(snap), real_report) == []
    for rel in FX.manifest.allowed_files:
        original = FX.manifest_bytes if rel == "ghostproof-fixture.json" else FX.read(rel)
        assert snap["files"][rel].encode("utf-8") == original  # exact bytes after decoding


def test_snapshot_is_independent_of_the_evidence_hash(real_report, snap):
    assert "snapshot" not in json.dumps(real_report["evidence_payload"])


def mutate(snap, fn):
    s = copy.deepcopy(snap)
    fn(s)
    return enc(s)


def test_revision_mismatch_is_rejected(real_report, snap):
    p = verify_snapshot(mutate(snap, lambda s: s.update(evaluated_source_revision="1" * 40)), real_report)
    assert any("revision" in x for x in p)


def test_revision_equality_alone_is_not_sufficient(real_report, snap):
    def tamper(s):
        s["files"]["payment/retry.py"] = s["files"]["payment/retry.py"].replace("= 3", "= 9")
    p = verify_snapshot(mutate(snap, tamper), real_report)
    assert p and any("digest" in x for x in p)
    assert not any("revision" in x for x in p)  # revisions match; digests still reject it


def test_declared_digests_cannot_hide_changed_text(real_report, snap):
    def tamper(s):
        s["files"]["tests_weak/test_retry.py"] += "\n# edited\n"
        s["file_digests"]["tests_weak/test_retry.py"] = file_digest(s["files"]["tests_weak/test_retry.py"].encode())
    assert any("digests differ" in x for x in verify_snapshot(mutate(snap, tamper), real_report))


def test_manifest_text_change_is_rejected(real_report, snap):
    assert verify_snapshot(mutate(snap, lambda s: s["files"].update({"ghostproof-fixture.json": s["files"]["ghostproof-fixture.json"] + " "})), real_report)


def test_unexpected_and_missing_files_are_rejected(real_report, snap):
    p = verify_snapshot(mutate(snap, lambda s: s["files"].update({"extra.py": "x = 1\n"})), real_report)
    assert any("unexpected" in x for x in p)
    p = verify_snapshot(mutate(snap, lambda s: s["files"].pop("tests_improved/test_retry.py")), real_report)
    assert any("missing" in x for x in p)


@pytest.mark.parametrize("bad", ["../x.py", "/etc/passwd", "a\\b.py", "a//b.py", "./a.py", "", "C:/x"])
def test_invalid_paths_are_rejected(real_report, snap, bad):
    p = verify_snapshot(mutate(snap, lambda s: s["files"].update({bad: "x"})), real_report)
    assert any("invalid paths" in x for x in p)


def test_duplicate_json_keys_bom_and_garbage_are_rejected(real_report, snap):
    good = enc(snap)
    assert verify_snapshot(good.replace(b'"files":{', b'"files":{"a.py":"1","a.py":"2",', 1), real_report)
    assert verify_snapshot(b"\xef\xbb\xbf" + good, real_report)
    assert verify_snapshot(b"{", real_report)
    assert verify_snapshot(good.replace(b'"fixture_id"', b'"fixture_id":"payment_retry","fixture_id"', 1), real_report)


def test_unknown_or_missing_fields_are_rejected(real_report, snap):
    assert verify_snapshot(mutate(snap, lambda s: s.update(extra=1)), real_report)
    assert verify_snapshot(mutate(snap, lambda s: s.pop("files")), real_report)


def test_replacement_character_is_rejected(real_report, snap):
    p = verify_snapshot(mutate(snap, lambda s: s["files"].update({"payment/retry.py": s["files"]["payment/retry.py"] + "\ufffd"})), real_report)
    assert any("replacement character" in x for x in p)


def test_fixture_id_mismatch_is_rejected(real_report, snap):
    assert any("fixture_id" in x for x in verify_snapshot(mutate(snap, lambda s: s.update(fixture_id="other")), real_report))


def test_snapshot_failure_does_not_invalidate_the_report(real_report, snap):
    assert verify_snapshot(mutate(snap, lambda s: s.update(fixture_id="other")), real_report)
    rp.validate_report(real_report)  # the Report stays valid and displayable


def test_crlf_unicode_and_trailing_newline_cases_round_trip(tmp_path):
    """Exact bytes survive: CRLF, LF, no trailing newline, and Unicode."""
    from types import SimpleNamespace
    files = {"a.py": "x = 'é€😀'\r\ny = 2\r\n", "b.py": "z = 1\n", "c.py": "w = 0", "ghostproof-fixture.json": "{}\n"}
    fx = SimpleNamespace(fixture_id="demo", manifest_bytes=files["ghostproof-fixture.json"].encode(),
                         manifest_digest=manifest_digest(b"{}\n"), production_code_digest="0" * 64,
                         file_digests={k: file_digest(v.encode()) for k, v in files.items() if k != "ghostproof-fixture.json"},
                         manifest=SimpleNamespace(allowed_files=tuple(files)), read=lambda r: files[r].encode())
    s = build_snapshot(fx, REV)
    decoded = canonical.decode(serialize_snapshot(s))
    for k, v in files.items():
        assert decoded["files"][k].encode("utf-8") == v.encode("utf-8")
    assert decoded["files"]["a.py"].count("\r\n") == 2 and not decoded["files"]["c.py"].endswith("\n")
