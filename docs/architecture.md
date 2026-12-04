# Architecture

GhostProof has one measuring engine and two thin ways to reach it. The page you see is a reader of the evidence, not a second implementation.

```
                       bundled, reviewed Fixture (payment_retry)
                       files + SHA-256 digests + manifest + CC-1
                                     |
                                     v
 CLI  ───────────────►  ghostproof.engine.run.run_fixture  ◄───────────────  Backend (FastAPI)
 (fixture id, out path)   registry → claims → baselines →                    (fixture id only,
                          mutation → bounded pytest subprocesses →            one run at a time)
                          conservative classifier → canonical Report
                                     |
                                     v
                    Report = Evidence_Payload (hashed) + run_metadata (not hashed)
                                     |
              ┌──────────────────────┼───────────────────────┐
              v                      v                       v
   evidence/recorded/        ghostproof compare        Frontend (React, static)
   payment_retry.json        identical / different     validates the Report, recomputes the hash,
   (committed, frozen)       / not comparable          then renders the Workbench
```

## The engine (`ghostproof/engine/`)

- Python 3.12, standard library and pytest only. A test enforces that it never imports FastAPI, pydantic, Hypothesis, httpx or Frontend code.
- **Registry**: loads only the allowlisted Fixture files and rejects any digest mismatch, path escape or outside symlink.
- **Claims**: `@pytest.mark.req("PAY-003")` markers decide which tests claim which requirement.
- **Baselines**: each claim runs twice on unmodified code. A failing or unstable baseline blocks that pair and its mutants are recorded as NOT_RUN with the reason.
- **Mutation**: three operator families (comparison replacement, boolean connector replacement, boolean negation) change one operation at a time at exact byte ranges, in a fixed order, with stable ids.
- **Execution**: each execution is a separate pytest subprocess in a disposable copy with a fixed command line, a short environment allowlist, a timeout and process-group termination. This gives repeatability, not a security sandbox (`docs/threat-model.md`).
- **Classifier**: pure and total. It reads per-phase results, never the exit code alone. A crash, skip, xfail, setup or teardown error, timeout or inconsistent record can never be KILLED or SURVIVED. Eleven exact outcome codes.
- **Report**: Canonical_JSON (`docs/canonical-json.md`). The Evidence_Hash covers the measured Evidence_Payload. Run ids, timestamps, revision, environment and diagnostics live in `run_metadata`, which is never hashed or compared.

## The Backend (`ghostproof/backend/`)

Six operations under `/api/v1` (`contracts/openapi.json`): health, fixture list, fixture detail, start a run (body: a fixture id and nothing else), run status, run report. One run at a time, a second request gets 409 `busy`. It adds nothing to the measured payload. A client cannot send a path, command, marker expression or any execution parameter. Hosting: Render Free, single worker, no database, no disk. State lives in process memory.

## The Frontend (`frontend/`)

A static React and TypeScript app on Cloudflare Pages. At load it parses the bundled recorded Report with a strict schema, checks the invariants and recomputes the SHA-256 of the Canonical_JSON payload in the browser. It then rebuilds the verified source files from the committed snapshot and shows:

- the hero comparison, counted from the validated Report,
- Mutation DNA, Ghost Lens, the requirement-to-test trace, Parallel Realities and Evidence Flow, each with an equivalent table,
- provenance, labelled Recorded evidence or Live run, and the limitations.

The recorded evidence needs no Backend. If the Backend is awake, the page can start a live run and offer **Open in workspace**. A live run never replaces the recorded report on its own. The TypeScript and Python canonical encoders share test vectors (`contracts/canonical-vectors.json`).

## What keeps it honest

- One run path (`run_fixture`) for the CLI and the Backend, so the hosted result can be compared with a local one.
- CI re-runs the reference experiment on Linux and compares it with the report recorded on macOS: `identical`.
- Generated contracts and snapshots are checked for staleness in CI.
- `docs/verification-matrix.md` lists every acceptance criterion with its evidence and marks what is partial or pending.
