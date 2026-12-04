from __future__ import annotations

import pytest

from ghostproof.engine import report as report_mod
from ghostproof.engine.run import run_fixture


@pytest.fixture(scope="session")
def real_report() -> dict:
    """One real Run of the bundled Fixture through the official runner (about 4 seconds)."""
    rep = run_fixture("payment_retry", environment_label="local", evidence_source="live",
                      evaluated_source_revision="0" * 40)
    report_mod.validate_report(rep)
    return rep
