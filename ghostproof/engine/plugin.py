"""In-repo pytest plugin: exact per-phase records without third-party plugins (Requirements 9.1, 4.1).

Loaded explicitly with ``-p ghostproof.engine.plugin``. Writes one JSON object per line to the path
given by ``--ghostproof-report``: ``collect_error``, ``inventory``, ``phase`` and a final ``complete``
record. Reads no Fixture input. Standard library only.
"""

from __future__ import annotations

import json

_state: dict = {"fh": None, "count": 0}


def pytest_addoption(parser):
    parser.addoption("--ghostproof-report", action="store", default=None, dest="ghostproof_report",
                     help="GhostProof structured record file (JSON lines)")


def _write(record: dict) -> None:
    fh = _state["fh"]
    if fh is None:
        return
    fh.write(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
    fh.flush()
    _state["count"] += 1


def pytest_configure(config):
    path = config.getoption("ghostproof_report", default=None)
    if path:
        _state["fh"] = open(path, "w", encoding="utf-8")
        _state["count"] = 0


def _arg(v):
    return v if isinstance(v, str) else {"type": type(v).__name__}


def pytest_collectreport(report):
    if report.failed:
        text = str(report.longrepr)[:1024] if report.longrepr is not None else ""
        crash = getattr(report.longrepr, "reprcrash", None)
        message = getattr(crash, "message", "") or ""
        _write({"kind": "collect_error", "node_id": report.nodeid, "error_code": "collection_failed",
                "exception_type": message.split(":", 1)[0][:100], "text": text})


def pytest_collection_finish(session):
    items = []
    for item in session.items:
        marks = [{"args": [_arg(a) for a in m.args], "kwargs": sorted(m.kwargs)} for m in item.iter_markers("req")]
        items.append({"node_id": item.nodeid, "req": marks})
    _write({"kind": "inventory", "items": items})


def pytest_runtest_logreport(report):
    when = report.when
    if when == "setup":
        state = "passed" if report.passed else ("skipped" if report.skipped else "error")
    elif when == "call":
        wasxfail = hasattr(report, "wasxfail")
        if report.passed:
            state = "xpassed" if wasxfail else "passed"
        elif report.skipped:
            state = "xfailed" if wasxfail else "skipped"
        elif isinstance(report.longrepr, str) and report.longrepr.startswith("[XPASS(strict)]"):
            # A test that sets xfail(strict=True) itself overrides the trusted ini. pytest then reports the
            # unexpected pass as a failure, which would look like a kill. Record it as what it is.
            state = "xpassed"
        else:
            state = "failed"
    elif when == "teardown":
        state = "error" if report.failed else "passed"
    else:
        return
    _write({"kind": "phase", "node_id": report.nodeid, "phase": when, "state": state})


def pytest_sessionfinish(session, exitstatus):
    _write({"kind": "complete", "exitstatus": int(exitstatus), "records": _state["count"]})
    fh = _state["fh"]
    if fh is not None:
        fh.close()
        _state["fh"] = None
