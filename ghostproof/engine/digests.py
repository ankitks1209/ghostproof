"""File_Digest, Manifest_Digest and Production_Code_Digest (Requirements 1.3, 1.8, 2.5)."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_digest(data: bytes) -> str:
    """File_Digest: SHA-256 of one file's exact bytes."""
    return sha256_hex(data)


def manifest_digest(manifest_bytes: bytes) -> str:
    """Manifest_Digest: SHA-256 of the Fixture_Manifest's exact bytes."""
    return sha256_hex(manifest_bytes)


def production_code_digest(file_digests: Mapping[str, str]) -> str:
    """Production_Code_Digest over ``"<relpath>\\n<sha256>\\n"`` lines sorted by relpath.

    ``file_digests`` maps each Production_Code relpath to its File_Digest. The result is
    independent of the mapping's iteration order."""
    h = hashlib.sha256()
    for rel in sorted(file_digests, key=lambda p: p.encode("utf-8")):
        h.update(f"{rel}\n{file_digests[rel]}\n".encode("utf-8"))
    return h.hexdigest()
