"""Generate docs/verification-matrix.md: every acceptance criterion of Requirements 1 to 21 with its evidence and status.

Usage:
    .venv/bin/python scripts/build_verification_matrix.py          # write the file
    .venv/bin/python scripts/build_verification_matrix.py --check  # fail if the file is stale

Status values are deliberate. "Verified" needs evidence in the repository. A criterion that is only partly covered is
"Partial" with the gap named. Hosted checks that were not taken are "Not measured" with the reason. Owner confirmations without an artifact are labelled as such. Nothing is marked
verified because it is plausible.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "verification-matrix.md"

STATUS = {
    "T": "Verified (test)", "C": "Verified (CI)", "B": "Verified (local browser)", "H": "Verified (human, Gate A)",
    "D": "Documented", "P": "Partial", "N": "Not measured (reason recorded)", "M": "Measured (hosted, Gate B decided)", "O": "Confirmed by the owner (no artifact)",
}

# short names for evidence files
F = {
    "reg": "tests/engine/test_registry.py", "man": "tests/engine/test_manifest.py", "cls": "tests/engine/test_classify.py",
    "mut": "tests/engine/test_mutation.py", "gap": "tests/engine/test_mutation_gap_scan.py", "fix": "tests/engine/test_payment_retry_fixture.py",
    "run": "tests/engine/test_runner_integration.py", "mk": "tests/engine/test_markers.py", "rep": "tests/engine/test_report.py",
    "orch": "tests/engine/test_run_orchestration.py", "cli": "tests/engine/test_cli.py", "snap": "tests/engine/test_snapshot.py",
    "demo": "tests/engine/test_demonstration.py", "rec": "tests/engine/test_recorded_evidence.py", "vec": "tests/engine/test_canonical_vectors.py",
    "can": "tests/engine/test_canonical_digests.py", "repro": "tests/test_reproducibility.py", "ctl": "tests/backend/test_controller.py",
    "api": "tests/backend/test_api.py", "mem": "tests/backend/test_memory.py", "ind": "tests/engine/test_engine_independence.py",
    "fcan": "frontend/src/report/canonical.test.ts", "frep": "frontend/src/report/report.test.ts", "fsnap": "frontend/src/report/snapshot.test.ts",
    "fmod": "frontend/src/model/model.test.ts", "ci": ".github/workflows/ci.yml", "ui": "docs/ui-design.md",
    "uiv": "docs/ui-verification/keyboard-and-motion.json", "axe": "docs/ui-verification/axe-and-layout.json",
    "ga": "docs/feasibility/gate-a-results.md", "gb": "docs/feasibility/gate-b.md", "gbh": "docs/feasibility/gate-b-historical-observations-0c2b723.md",
    "tm": "docs/threat-model.md", "rd": "README.md", "lim": "docs/limitations.md", "repd": "docs/reproducibility.md", "fx": "docs/fixtures/payment_retry.md",
    "canon": "docs/canonical-json.md", "pk": "docs/release/packaging-verification.md", "render": "render.yaml", "rc": "docs/report-contract.md",
    "live": "frontend/scripts/browser-checks/live.mjs", "ev": "frontend/scripts/verify-bundled-evidence.mjs",
}
CI_RUN = "CI run 47352129591 (https://github.com/ankitks1209/ghostproof/actions/runs/47352129591)"

E: dict[str, tuple[str, str, str]] = {}


def add(ids: str, status: str, evidence: str, note: str = "") -> None:
    for i in ids.split():
        E[i] = (status, evidence, note)


# --- Requirement 1 to 4
add("1.1", "T", f"{F['reg']} (default root is the bundled directory)")
add("1.2 1.3 1.5", "T", f"{F['reg']} (extra, missing and tampered files; exclusion reasons)")
add("1.4", "T", f"{F['reg']} (reverify), {F['orch']} (integrity failure fails the Run)")
add("1.6", "T", f"{F['reg']} (missing and ambiguous symbols)")
add("1.7", "T", f"{F['fix']} (exactly one Fixture, no exclusions), {F['fx']}")
add("1.8", "T", f"{F['rec']} (Manifest_Digest recorded in Comparable_Inputs)")
add("1.9 1.10", "T", f"{F['reg']} (path escape, outside symlinks)")
add("1.11", "D", f"{F['rd']}, {F['lim']}, {F['tm']}")
add("2.1 2.2 2.3 2.6", "T", f"{F['reg']} (partition, shared production code, overlapping test files), {F['fix']}")
add("2.4", "T", f"{F['orch']} (shared inventory), {F['mut']} (Mutant_ID test independence)")
add("2.5", "T", f"{F['rec']}, {F['rep']} (digests in the Report)")
add("3.1 3.2 3.3 3.4 3.5 3.7", "T", F["man"])
add("3.6", "T", f"{F['man']} (Property 5, Hypothesis)")
add("4.1 4.2 4.3 4.4 4.6", "T", F["mk"])
add("4.5", "T", f"{F['orch']} (empty Claim), {F['mk']}")
add("4.7", "T", f"{F['demo']}, {F['rep']} (claim lists in the Report)")
# --- Requirement 5
add("5.1 5.2 5.3 5.11 5.12 5.13", "T", f"{F['mut']}, {F['gap']}")
add("5.4 5.5 5.6 5.14 5.15", "T", f"{F['mut']} (Properties 10, 11, 14, Hypothesis)")
add("5.7", "P", f"{F['cls']} (INVALID_MUTANT precedence), {F['mut']}", "Generation flags a mutant that parses but fails compile(), but no real sample that does so exists. Only the classification of the flag is tested.")
add("5.8", "P", f"{F['mut']}, {F['rep']} (discard counts and records)", "The no_op discard is counted and reported, but no input produces a no-op mutation, so the path is not exercised end to end.")
add("5.9", "T", f"{F['mut']} (bundled files never written)")
add("5.10", "T", f"{F['rep']} (labels fixed by the schema), {F['rc']}")
# --- Requirement 6 and 7
add("6.1", "T", f"{F['man']} (exactly one challenge)")
add("6.2 6.3 6.4", "T", f"{F['orch']}, {F['rep']}, {F['demo']}")
add("6.5", "T", f"{F['orch']} (challenge apply failure)")
add("6.6", "T", f"{F['fix']} (CC-1 distinct from every generated mutant)")
add("6.7", "T", f"{F['fix']} (frozen digests), {F['fx']} (human approval record)", "The approval itself is a human act recorded in the fixture document.")
add("7.1 7.4", "T", F["orch"])
add("7.2 7.3 7.7", "T", f"{F['cls']} (baseline table), {F['orch']}")
add("7.5 7.6 7.8", "T", f"{F['rep']}, {F['demo']} (two samples with Phase_Results), {F['rc']}")
# --- Requirement 8 and 9
add("8.1 8.3 8.4 8.5 8.6 8.7 8.8", "T", F["run"])
add("8.2", "T", f"{F['run']} (stray configuration has no effect), {F['rep']} (argv template recorded)")
add("8.9", "P", f"{F['cls']} (launch, copy and digest failures classified), {F['run']}", "Real failure injection exists for the digest gate and cleanup. Launch and copy failures are tested only through their classification.")
add("8.10", "T", f"{F['rep']} (argv template, environment names and timeouts in Comparable_Inputs)")
add("9.1 9.2 9.3 9.4 9.5 9.6 9.7 9.8 9.9 9.10 9.11 9.12 9.13 9.14 9.15 9.16", "T", f"{F['cls']} (Properties 19 to 21), {F['run']} (real pytest subprocesses)")
add("9.17", "T", f"{F['mut']} (loop-exit mutation retained), {F['run']} (TIMEOUT), {F['demo']} (no outcome dropped)")
# --- Requirement 10
add("10.1 10.2 10.3 10.4 10.5 10.11", "T", f"{F['rep']} (Properties 22, 23), {F['frep']}")
add("10.6", "T", f"{F['demo']} (no tuning, nothing filtered)")
add("10.7 10.8 10.9", "T", f"{F['rep']}, {F['orch']}")
add("10.10", "T", f"{F['rep']} (no coverage figure in the payload)")
add("10.12", "T", f"{F['orch']} (blocked pairs keep the full inventory as NOT_RUN)")
# --- Requirement 11
add("11.1 11.2 11.3 11.4 11.5 11.6", "T", f"{F['rep']} (Properties 24, 25), {F['can']}, {F['vec']}, {F['fcan']}, {F['frep']}")
add("11.7", "C", f"{F['repro']}, {F['ci']} (fresh Linux Report compared with the macOS Recorded_Report), {CI_RUN}")
add("11.8", "T", f"{F['cli']} (Run_Metadata ignored by compare), {F['rc']}")
add("11.9", "T", f"{F['rep']} (no host paths in the Report), {F['run']}")
add("11.10", "T", f"{F['rec']} (revision recorded, evidence_source recorded)")
add("11.11", "D", f"{F['canon']}")
add("11.12 11.13", "D", f"{F['rd']}, {F['lim']}, {F['repd']}, the Limitations_Statement in every Report")
# --- Requirement 12 and 13
add("12.1 12.2 12.3 12.6", "T", F["cli"])
add("12.4", "T", f"{F['cli']} (CLI and Backend share run_fixture), {F['api']} (hosted-path Report equals the Recorded_Report)")
add("12.5", "T", F["ind"])
add("13.1 13.2 13.7", "C", f"{F['ci']}, {CI_RUN}")
add("13.3", "P", f"{F['cli']} (compare exits 1 and prints differing paths), {F['ci']}", "The failing path of the workflow was not exercised on GitHub.")
add("13.4", "C", f"{F['ci']} (label ci), {F['cli']}")
add("13.5", "D", f"{F['rd']}, {F['tm']}, {F['lim']}")
add("13.6", "C", f"{F['cli']} (metadata-only differences compare identical), {CI_RUN}")
# --- Requirement 14 and 15
add("14.1 14.2 14.3", "T", f"{F['api']} (invalid, extra-field and unknown-fixture requests start nothing)")
add("14.4 14.5", "T", f"{F['api']} (exactly six operations, no input selects code)")
add("14.6 14.7 14.8 14.9", "D", f"{F['tm']}, {F['rd']}, {F['lim']}, the Limitations panel in the Frontend ({F['ui']})")
add("15.1", "M", f"{F['ctl']}, {F['api']}, docs/feasibility/gate-b-results.md", "Hosted: 202 in 0.418 s and 0.411 s against the 2 s provisional limit, one client, one day.")
add("15.2 15.3 15.4 15.6 15.7 15.13", "T", f"{F['ctl']}, {F['api']}")
add("15.5", "T", f"{F['orch']} (deadline exhaustion), {F['ctl']} (failed Run keeps its Report)")
add("15.8", "P", f"{F['ctl']}", "State lives in process memory by construction (no persistence code). No test asserts the absence of storage.")
add("15.9", "T", f"{F['ctl']}, {F['api']} (Property 28, concurrent barrier tests)")
add("15.10 15.11 15.12", "T", f"{F['ctl']} (Property 29)")
# --- Requirement 16
add("16.1 16.2 16.3 16.5 16.6 16.8 16.9", "T", F["api"])
add("16.4", "T", f"{F['api']} (byte-exact sources: LF, CRLF, no trailing newline, Unicode)")
add("16.7", "T", f"{F['api']} (committed contracts/openapi.json is not stale), {F['ci']}")
# --- Requirement 17
add("17.1", "B", f"{F['live']} (fixture list from the API, Explorer lists both suites' files)", "Verified in a real browser against a local Backend. Not part of CI.")
add("17.2", "B", f"{F['live']} (POST body carries only fixture_id; only approved endpoints requested)")
add("17.3", "B", f"{F['live']} (status counts from the Backend: 11 of 22), {F['fmod']} (state machine)", "Polling interval is 2 s in the code.")
add("17.4 17.5 17.6 17.7", "B", f"{F['axe']} and screenshots in docs/ui-verification/screenshots, {F['fmod']} (view model reconciles with the Report)")
add("17.8", "B", f"{F['ui']}, docs/ui-verification/screenshots (Provenance and Limitations panels)")
add("17.9", "T", f"{F['frep']} (original bytes preserved for download), {F['ev']}")
add("17.10", "T", f"{F['frep']}, {F['fcan']}")
add("17.11", "P", f"{F['frep']} (loader returns a failure with no partial result)", "The read-failure screen exists but was not driven in a browser.")
add("17.12", "B", f"{F['uiv']} (keyboard-only path), {F['axe']} (axe 0 violations), {F['ui']}")
add("17.13", "B", f"{F['uiv']} (live-region text observed)", "Announcements verified as live-region text only. No screen reader was used.")
add("17.14", "B", f"{F['uiv']} (measured focus ring: amber, 2px, offset 2px)")
add("17.15", "B", "docs/ui-verification/rendered-contrast.json (lowest text ratio 5.87:1)")
add("17.16", "D", f"{F['rd']}, {F['lim']}, {F['ui']}")
# --- Requirement 18
add("18.1", "B", f"{F['ev']}, {F['axe']} (recorded view loads with no Backend configured)")
add("18.2 18.3", "B", f"{F['live']} (live badge), docs/ui-verification/screenshots")
add("18.4", "P", "frontend/src/report/recorded.ts", "The loader refuses a Report whose Evidence_Source is not recorded, but no test or browser run drives that refusal.")
add("18.5", "B", f"{F['live']} (health requested on load)")
add("18.6 18.7", "T", f"{F['fmod']} (state machine: starting, unavailable, retry)", "The unavailable state with Retry was also seen in the browser run with no Backend configured.")
add("18.8 18.9 18.11", "P", f"{F['fmod']} (busy, failed with reason, HTTP error states)", "State machine tested. The UI messages were not driven in a browser. A deadline failure shows the generic failed state with its reason.")
add("18.10", "P", f"{F['rep']}, {F['frep']} (incomplete_analysis invariants), frontend/src/components/EvidenceTables.tsx", "No incomplete report was displayed in a browser.")
add("18.12 18.13", "T", f"{F['fsnap']}, {F['snap']}, {F['ev']}")
add("18.14", "T", f"{F['fsnap']}, {F['snap']} (a failed snapshot never invalidates the Report)", "The Lens message for withheld context was not driven in a browser.")
add("18.15", "D", f"{F['ui']}, {F['rc']}, {F['lim']}")
# --- Requirement 19
add("19.1 19.2 19.3", "H", f"{F['ga']} (human decision PASS, A1 to A10)")
add("19.4", "M", "docs/feasibility/gate-b-results.md, scripts/gate_b.py, docs/feasibility/gate-b-hosted-evidence-cycle1", "Gate B executed against the hosted Backend: script runs, browser live run observed, owner decision PASS with documented exceptions on 2026-12-04. Cold start, recovery after hibernation and sleeping-Backend reachability were not measured (see 19.6 and 19.10).")
add("19.5", "M", "docs/feasibility/gate-b-results.md, docs/feasibility/gate-b-hosted-evidence/gate-b-results.json, docs/feasibility/gate-b-hosted-evidence-cycle1/recovery/gate-b-results.json", "Three hosted runs: size 34,240 B, 409 matched, compatible, identical to the CLI and recorded reports, lifetime memory peaks 111,538,176 B and 106,057,728 B (upper bounds, not per request).")
add("19.6", "N", "docs/feasibility/gate-b-results.md, docs/feasibility/gate-b-hosted-evidence-cycle1/first-request-latency.txt", "Not measured. Reason recorded: hibernation could not be established (a first request after attempted inactivity took 1.10 s, an observed latency). Requirement 19.6 allows a reason in place of a measurement. The owner accepted this on 2026-12-04.")
add("19.7", "M", "docs/feasibility/gate-b-results.md", "Memory limit met. The measured durations 61.41 s, 66.93 s and 66 s against the 60 s design target are target deviations accepted by the owner on 2026-12-04. Recorded as measurements of one deployment, not benchmarks.")
add("19.8", "D", "docs/feasibility/gate-b-results.md, docs/feasibility/gate-b-decision-proposal.md", "No Gate A or Gate B item with a measurement failed, so the stop rule was not triggered. The owner decided Gate B on 2026-12-04.")
add("19.9", "P", "docs/limits.md, ghostproof/engine/config.py (defaults unchanged)", "Values in use are recorded with their evidence in docs/limits.md and no default was changed. The health wait (90 s) and the 25 MiB retention budget have no measurement and are not claimed as validated.")
add("19.10", "P", f"{F['axe']} (recorded evidence loads with no Backend)", "Not observed on production while the Backend was in confirmed hibernation. The site is static and was reachable, and the no-Backend path was checked locally. The owner accepted this limitation on 2026-12-04. Requirement 19.10 has no reason clause, so it is not marked verified.")
# --- Requirement 20
add("20.1 20.2", "C", f"{F['ci']} (frontend build), frontend/src/api/client.ts (VITE_API_BASE_URL)")
add("20.3", "M", f"{F['render']}, docs/feasibility/gate-b-hosted-evidence-cycle1/recovery/hosted-report.json", "The hosted Reports record Python 3.12.16 on Linux from the single-worker service defined in render.yaml. A Backend revision was measured on one day.")
add("20.4", "M", f"{F['pk']}, docs/feasibility/gate-b-results.md", "The deployed Backend ran the reference experiment, so its artifact contains the bundled Fixture. Also verified locally with an isolated wheel.")
add("20.5", "D", f"{F['render']}, deploy/")
add("20.6", "O", f"{F['ga']} (A10 human billing verification), docs/feasibility/gate-b-results.md", "Re-checked at Gate B: the owner confirmed Render Free and Cloudflare Free with no payment method or add-on on 2026-12-04. No capture is stored in the repository.")
# --- Requirement 21
add("21.1 21.2 21.3", "T", f"{F['demo']}, {F['rec']}, {F['fx']}, {F['gbh']} (human-reported hosted agreement)")

CRITERIA_RE = re.compile(r"^### Requirement (\d+): (.*)$", re.M)


def criteria() -> list[tuple[str, str, list[tuple[str, str]]]]:
    t = (ROOT / ".kiro" / "specs" / "ghostproof-mvp" / "requirements.md").read_text()
    parts = CRITERIA_RE.split(t)
    out = []
    for i in range(1, len(parts), 3):
        n, title, body = parts[i], parts[i + 1], parts[i + 2]
        crit = re.findall(r"^(\d+)\. (.*)$", body.split("#### Acceptance Criteria")[-1].split("\n## ")[0], flags=re.M)
        out.append((n, title, [(f"{n}.{c}", x) for c, x in crit]))
    return out


def render() -> str:
    reqs = criteria()
    all_ids = [i for _, _, c in reqs for i, _ in c]
    missing = [i for i in all_ids if i not in E]
    extra = [i for i in E if i not in all_ids]
    if missing or extra:
        raise SystemExit(f"matrix mapping mismatch: missing {missing}, unknown {extra}")
    counts: dict[str, int] = {}
    for i in all_ids:
        counts[STATUS[E[i][0]]] = counts.get(STATUS[E[i][0]], 0) + 1
    lines = [
        "# Requirements verification matrix",
        "",
        "Generated by `scripts/build_verification_matrix.py` from `.kiro/specs/ghostproof-mvp/requirements.md` and the evidence map in that script. A test fails if this file is stale or misses a criterion.",
        "",
        "Status values:",
        "",
        "| Status | Meaning |",
        "|---|---|",
        "| Verified (test) | An automated test in the repository checks it. The tests run in CI. |",
        "| Verified (CI) | The CI workflow itself checks it. |",
        "| Verified (local browser) | A scripted check in real Chrome against a local build or local Backend (`docs/ui-verification/`). Not part of CI. |",
        "| Verified (human, Gate A) | Recorded by the human in `docs/feasibility/gate-a-results.md`. |",
        "| Documented | A required statement exists in the named document. |",
        "| Partial | Some of the criterion is verified. The note names what is not. |",
        "| Measured (hosted, Gate B decided) | Measured on the hosted deployment on one day (`docs/feasibility/gate-b-results.md`). Not a benchmark. |",
        "| Not measured (reason recorded) | The check was not taken. The reason is in the note. Not represented as verified. |",
        "| Confirmed by the owner (no artifact) | The project owner confirmed it. The repository holds no capture. |",
        "",
        "**Gate B** was decided by the project owner on 2026-12-04: **PASS with documented exceptions** (`docs/feasibility/gate-b-results.md`). The exceptions are the three duration deviations (61.41 s, 66.93 s, 66 s against 60 s), the cold-start and recovery checks that were not measured (19.6), and the unobserved frontend reachability during confirmed hibernation (19.10, Partial).",
        "",
        f"Totals over {len(all_ids)} criteria: " + "; ".join(f"{k} {v}" for k, v in sorted(counts.items(), key=lambda kv: -kv[1])) + ".",
        "",
        "Evidence from the human-reported hosted run at revision `0c2b723` (`docs/feasibility/gate-b-historical-observations-0c2b723.md`) is historical. It is kept apart from the measurements of the final release, and it is cited only where a criterion concerns the hosted result.",
        "",
    ]
    for n, title, crit in reqs:
        lines += [f"## Requirement {n}: {title}", "", "| ID | Criterion | Status | Evidence | Note |", "|---|---|---|---|---|"]
        for cid, text in crit:
            st, ev, note = E[cid]
            short = text if len(text) <= 110 else text[:107].rstrip() + "..."
            cells = [cid, short.replace("|", "\\|"), STATUS[st], ev.replace("|", "\\|"), note.replace("|", "\\|")]
            lines.append("| " + " | ".join(cells) + " |")
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    text = render()
    if "--check" in sys.argv:
        if not OUT.exists() or OUT.read_text() != text:
            print("docs/verification-matrix.md is stale: run scripts/build_verification_matrix.py", file=sys.stderr)
            raise SystemExit(1)
        print("verification matrix is current")
    else:
        OUT.write_text(text)
        print(f"wrote {OUT}")
