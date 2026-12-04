# Gate B manual runbook (coordinated order)

Use this order for steps 6 to 10 of `docs/feasibility/gate-b.md`. It replaces the order given there. Step 9 as originally written ("open the Pages URL during step 7's wait") would wake the Backend and invalidate the cold-start measurement, because the page calls `GET /api/v1/health` as soon as it loads.

Production under test: Backend revision `36a5c8baf842f65480332184b6d5408a7686d1fd` (Render Free), Frontend `de60313` (Cloudflare Pages). Nothing here changes either deployment.

## The one rule: no hosted traffic during an idle window

The Free plan stops the service after 15 minutes without an inbound request. A cold start can only be measured if the service has been idle for at least 16 minutes. Each of these wakes it and restarts the clock:

- opening, reloading or leaving open `https://ghostproof.pages.dev` (the page calls `/health` and `/fixtures`; a tab that finds the Backend unavailable keeps retrying for about 90 seconds),
- `curl`, `scripts/gate_b.py`, a browser address-bar visit or a link preview of the Render URL,
- an uptime monitor, an agent session or a teammate doing any of the above.

Allowed during an idle window: reading GitHub, the Render and Cloudflare dashboards (they do not call the service), editing the Devpost text, and the local CLI. The coding agent sends no hosted request from the moment you start the clock.

The last hosted request from the agent side was before 19:36 UTC on 2026-12-04 (the production smoke test and a `/health` check after the `de60313` CI run). Count your idle time from the later of that and your own last request.

## Preparation (local, any time)

```bash
cd ~/Developer/Projects/ghostproof
export BASE=https://ghostproof-backend-rhmi.onrender.com
mkdir -p gate-b-manual            # not ignored by git: do not commit it, the agent preserves it later after a privacy check
.venv/bin/python -m ghostproof.cli --help >/dev/null && echo "local CLI ok"
```

Close every GhostProof tab. Write down the UTC time of your last hosted request: `date -u +%FT%TZ`.

## Cycle 1: cold start, recovery, browser live run (about 15 minutes after the idle window)

Start no earlier than 16 minutes after your last hosted request. If that request was before 19:36 UTC, the earliest start is 19:52 UTC.

**Step 7, cold start.** One request, nothing else first:

```bash
date -u +%FT%TZ | tee gate-b-manual/cold-start.txt
curl -sS -o gate-b-manual/cold-start-body.json -w 'http=%{http_code} total=%{time_total}s connect=%{time_connect}s starttransfer=%{time_starttransfer}s\n' "$BASE/api/v1/health" | tee -a gate-b-manual/cold-start.txt
date -u +%FT%TZ | tee -a gate-b-manual/cold-start.txt
cat gate-b-manual/cold-start-body.json
```

`total` is the cold-start time. The body must show revision `36a5c8baf842f65480332184b6d5408a7686d1fd`. If the revision differs, stop: the service was redeployed and the Gate B measurements no longer match it. If `total` is much smaller than a few seconds, the service was not asleep. Record that and repeat after a longer idle window instead of reporting a cold start.

**Step 8, recovery.** Immediately, into a new folder (the earlier `gate-b-hosted` evidence is preserved and must not be overwritten):

```bash
.venv/bin/python scripts/gate_b.py --base-url "$BASE" --out-dir gate-b-hosted-recovery 2>&1 | tee gate-b-manual/recovery-console.txt
```

Record: whether the Run completed 22 of 22, the Report `identical` to the CLI report and to the recorded one, the 409 check, and the duration.

**Step 6, browser live run.** The Backend is now awake and the recovery Run has finished.

1. Open a private Chrome window and `https://ghostproof.pages.dev`. Wait for "Backend: live (0.1.0)".
2. Choose **Run live verification**. Write down the "N of 22 executions finished" counts you see. When it offers **Open in workspace**, choose it. The badge must say "Live run".
3. Choose **Download JSON** and note the file name.
4. Compare (the downloaded live Report against the recorded one, and against the Report from step 8):

```bash
.venv/bin/python -m ghostproof.cli compare evidence/recorded/payment_retry.json ~/Downloads/<downloaded-file>.json | tee gate-b-manual/browser-compare.txt
.venv/bin/python -m ghostproof.cli compare gate-b-hosted-recovery/hosted-report.json ~/Downloads/<downloaded-file>.json | tee -a gate-b-manual/browser-compare.txt
```

Both must print `identical`. Record the Chrome version (`chrome://version`) and any console errors (DevTools, Console).

## Between the cycles (about 16 minutes, no hosted traffic)

Close every GhostProof tab. Then, using only dashboards and local files:

**Step 10, zero cost.** In Render: the service shows the Free instance type, no payment method is required for it, and the workspace shows no database, disk, key-value store or add-on. In Cloudflare: the Pages project is on the Free plan, with no paid add-on. Write down what each page shows. Do not paste account IDs, emails or tokens anywhere.

Also review the Devpost text from `docs/submission/devpost.md` and watch your demo script (`docs/submission/demo-walkthrough.md`) without opening the application.

## Cycle 2: the Frontend while the Backend sleeps (about 5 minutes)

Start 16 minutes after your last hosted request of cycle 1 (the browser live run or the last `curl`, whichever was later).

**Step 9.** Open a private Chrome window with DevTools (Network tab) already open, then load `https://ghostproof.pages.dev`. Within a second or two you should see the recorded evidence, the badge "Recorded evidence", the hero comparison, Mutation DNA and the Lens, with the toolbar saying "Backend: starting" (and later "Backend: unavailable. Recorded evidence stays available." if the wake takes more than 90 seconds, which is the provisional health wait). Take a screenshot at that moment. Then watch the toolbar until it says "Backend: live" or "unavailable", and write down how long that took. If it says unavailable, press **Retry** once and record the result.

What you record: recorded evidence available while the Backend was asleep (yes or no), the status text you saw, and the time to "live".

## Single-window alternative (if time runs out)

Use only one idle window. At its end open the Pages page first (private window, DevTools Network open) for step 9, and write down the time until "Backend: live" and the duration of the `/api/v1/health` request in the Network tab. Then run step 8 and step 6 as above. Label the cold start "measured from the browser, not with curl", and do not present it as the step 7 measurement.

## What to send back

Paste the contents of `gate-b-manual/` and the console summaries, the Chrome version, the screenshot from step 9, and the Render and Cloudflare observations (no identifiers). The agent then preserves them under `docs/feasibility/`, fills the matching rows of `docs/feasibility/gate-b-results.md` with "measured" or "NOT MEASURED" and the reason, and stops. The Gate B decision, task 17.3 and the approval of measured values stay with you.

## If something fails

Stop and report it. Do not retry inside an idle window and do not tune anything. A failed mandatory item stops the affected work and needs your deployment decision (Requirement 19.8). A cold start that exceeds 90 seconds is a measurement, not a failure by itself. It is evidence for the health wait that task 17.3 would set.

## Status after the first cycle (2026-12-04, about 20:03 UTC)

The owner ran step 7, step 8 and step 6. Results and files: `docs/feasibility/gate-b-hosted-evidence-cycle1/`. The step 7 request took 1.10 s, which is what a running service gives, so it is recorded as an observed first-request latency and not as a cold start. Step 8 and step 6 completed and compared `identical`. Steps 9 and 10 and a confirmed cold start remain.

How to tell a real cold start next time: the single `curl` in step 7 should take clearly longer than a warm request (a warm `/health` took 0.4 to 1.1 s in these runs). A total of several seconds or more, or a failure or timeout followed by success, is evidence that the service was asleep. Also keep the `date -u` lines in the saved output, so the file has its own timestamps. Any request before the idle window ends, from anyone, invalidates it.

## Closed by the owner decision (2026-12-04)

The owner decided Gate B as PASS with documented exceptions. Steps 7 (cold start), 8 (recovery after hibernation) and 9 (Frontend while the Backend sleeps) were not completed as measurements and are accepted as NOT MEASURED with the reasons in `docs/feasibility/gate-b-results.md`. Step 10 was confirmed by the owner. This runbook is kept for anyone who wants to measure them later.
