# Gate B: full hosted acceptance (procedure)

Feasibility_Gate_B (Requirements 19.4 to 19.8, 19.10) measures the real Backend and Frontend on the free hosts. Record outcomes in `docs/feasibility/gate-b-results.md`.

Rules:

- Only a human marks Gate B passed. `scripts/gate_b.py` records measurements. It never decides.
- Results are measurements of one deployment on one day, not benchmarks.
- `docs/feasibility/gate-b-local-dryrun.json` is a **local dry run** of the script against a local Backend on macOS. It proves the script works. It is not hosted evidence, and its memory section is "not measured" because the local machine has no Linux cgroup.
- If any item fails or cannot be measured, apply the STOP rule: stop the affected work and ask for a deployment decision (Requirement 19.8).

## 1. Deploy (human, dashboard)

1. Confirm the revision to deploy: `git log -1 --format=%H origin/main` in the repository, then check that the same commit appears on GitHub.
2. Render: open the service `ghostproof-backend`, then **Settings**. Check these three fields match `render.yaml`. If they do not, edit them in the dashboard and save:
   - Build Command: `pip install -r requirements/runtime.txt -r requirements/backend.txt && pip install --no-compile --no-deps .`
   - Start Command: `uvicorn ghostproof.backend.app:app --host 0.0.0.0 --port $PORT --workers 1`
   - Health Check Path: `/api/v1/health`
3. Render: confirm the environment variable `GHOSTPROOF_ALLOWED_ORIGINS` is exactly `https://ghostproof.pages.dev` (no `*`, no trailing slash). Add nothing else. Render supplies `RENDER_GIT_COMMIT`, which the Backend reports as its revision.
4. Render: **Manual Deploy**, then **Deploy latest commit**. Wait for the log to end with the service live. Note the commit shown in the deploy header. Keep the plan on **Free**. Add no database, disk or add-on.
5. Cloudflare Pages: the production deployment builds from `main` automatically. Open **Deployments** and confirm the latest production build has the same commit and succeeded. `VITE_API_BASE_URL` must be `https://ghostproof-backend-rhmi.onrender.com` (it is read at build time).

## 2. Automated measurements

From the repository root, with the project environment (`source scripts/env.sh`):

```bash
.venv/bin/python scripts/gate_b.py --base-url https://ghostproof-backend-rhmi.onrender.com --out-dir gate-b-hosted
```

The first request may take about a minute while the service wakes. The script then:

| Step | Requirement | What it records |
|---|---|---|
| health | 19.5 | HTTP status, version and revision, first-request latency (labelled observed, not a hibernation test) |
| run start | 15.1 | `202` and the response time against the provisional 2 s |
| concurrent POST | 19.5 | a second POST while the Run is active must return `409` with `busy` and the active run id |
| poll to completion | 19.5, 19.7 | client-observed duration between the start request and the first terminal status, to within one 2 s poll, against the 60 s design target |
| report download | 19.5 | size in bytes, strict parse (hash and invariants), schema major, engine version match |
| hosted versus CLI | 19.5 | `compare_reports` of the hosted Report against a fresh local CLI Report and against the recorded report (expected `identical`) |
| aggregate peak memory | 19.5, 19.7 | cgroup v2 `memory.peak` of the Backend's cgroup from `run_metadata.diagnostics.cgroup_memory`, against 450,000,000 bytes |

Read the memory block carefully. `lifetime_peak_bytes` is the high-water mark of the whole container since it started. It is an upper bound, not a per-request value, and nothing resets it. It counts only if `status` is `ok`, `child_contained` and `server_contained` are true, `events.oom_kill` is 0, and `evidence_sufficient` is true. Otherwise record "not measured" with the reasons listed. Do not relax the 450 MB limit. The Render Free plan has 512 MB and its dashboard shows no application metrics.

## 3. Manual measurements

**Run these in the order given in `docs/feasibility/gate-b-manual-runbook.md`.** Opening the Pages URL wakes the Backend, so step 9 below must not be done during step 7's idle wait. The runbook also sets the idle rule and the evidence folders.

6. **Browser, live run.** Open `https://ghostproof.pages.dev` in a private window. Wait for "Backend: live". Choose **Run live verification**. Note the counts shown (they come from the Backend), then **Open in workspace**. Download JSON and confirm `ghostproof compare gate-b-hosted/hosted-report.json <downloaded file>` prints `identical`. Record the browser and version, and any console errors.
7. **Cold start.** Leave the Backend untouched for at least 16 minutes (the Free plan spins down after 15 minutes without traffic). Then run `curl -sS -w '\n%{time_total}\n' https://ghostproof-backend-rhmi.onrender.com/api/v1/health` and record the time. This is the measured cold start (Requirement 19.6). If you cannot wait, record "not measured" and the reason.
8. **Recovery.** Immediately after step 7, repeat step 2 once. Record whether the Run completed and whether the Report is `identical`.
9. **Frontend while the Backend sleeps (19.10).** During step 7's wait, open the Pages URL in a private window. The recorded evidence must load and the status must say "Backend starting" or "Backend unavailable". Record what you saw.
10. **Zero cost.** Re-check that Render shows Free compute with no payment method and no add-on, and that Cloudflare shows Free with no payment method.

## 4. Results and decision

Fill `docs/feasibility/gate-b-results.md` with the measured values and evidence paths. The comparisons with 60 s and 450 MB are recorded as single-deployment measurements. When Gate B is passed by the human, task 17.3 writes the validated values into `ghostproof/engine/config.py` and `docs/limits.md`, only after the human approves the numbers.
