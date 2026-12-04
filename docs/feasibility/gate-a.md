# Gate A: hosted execution smoke test (procedure)

Feasibility_Gate_A (Requirements 19.1 to 19.3, 19.8) proves, on the real hosted deployment, that a free Render web service can run bounded pytest subprocesses and that a Cloudflare Pages page can call it. Record outcomes in `docs/feasibility/gate-a-results.md`.

Scope (19.3): Gate A needs neither the full Verification_Engine, nor the full reference Run, nor a wait through the hosting hibernation period. It uses only the fixed probe in `probe/app.py`.

Rules:

- Only a human runs this procedure and only a human marks Gate A passed, after independently verifying the hosted execution. Agents must not mark it passed and must not fill in results.
- Results are measurements of one deployment on one day, not benchmarks.
- Local results (`docs/feasibility/gate-a-local.json`) are not hosted evidence. See section 6.
- Human-observed hosted readings from an earlier deployment are kept, unedited in meaning, in `docs/feasibility/gate-a-hosted-observations-d09085a.md`. That file is historical evidence for revision `d09085a` only. It is not the results table and does not mark any row or Gate A as passed.
- Hosted evidence is tied to the git revision that was deployed when it was taken. Record that revision with every reading. Readings taken on a revision without the cgroup instrumentation stay valid for that revision only and are not re-labelled. A reading from the instrumented revision is a new measurement and does not replace earlier ones.
- Facts about the free plans, the account steps and the env vars are in `deploy/README.md` and `deploy/cloudflare-pages.md`. They are not repeated here.

## STOP rule (Requirement 19.8)

If any item in the results table is FAIL, or cannot be measured, stop all implementation work affected by that item and ask the human for a deployment decision (alternative host, changed limits, or an accepted deviation). Do not start engine or Backend feature work until the human records Gate A as passed or approves an alternative.

## 1. Prerequisites, in order

1. **Public GitHub repository.** Creating it requires separate human approval. Agents must not create the repository, add a remote or push.
2. **Render.** Create the service from `render.yaml` (Blueprint, Free plan). Deploy manually. Note the Render URL, written `$RENDER` below (for example `https://ghostproof-backend.onrender.com`, no trailing slash).
3. **Cloudflare Pages.** Create the project per `deploy/cloudflare-pages.md`, with `VITE_API_BASE_URL` set to `$RENDER`. Note the Pages production URL, written `$PAGES` below (scheme and host only, no trailing slash).
4. **Wire the two.** In the Render dashboard set `GHOSTPROOF_ALLOWED_ORIGINS` to `$PAGES` (saving restarts the service). In Cloudflare Pages confirm `VITE_API_BASE_URL` equals `$RENDER`. Redeploy Pages, because Vite reads the variable at build time.
5. Set shell variables in each terminal you use:

```bash
RENDER="https://<your-service>.onrender.com"
PAGES="https://<your-project>.pages.dev"
```

The Render Free service sleeps after inactivity, so the first request can take about a minute. That is expected. Send `curl -sS --max-time 120 "$RENDER/health"` once to wake it before measuring.

## 2. Backend checks (curl)

Probe facts from `probe/app.py`: endpoints take no input (query strings and bodies are ignored). The probe timeout is 5 s. The `timeout` probe runs a 60 s sleep fixture and is killed after about 5 s (SIGTERM, then SIGKILL after a 2 s grace), so expect a response in roughly 5 to 7 s. Only one probe runs at a time, with no queue.

Use `--max-time 60` on POST calls. Pipe to `python3 -m json.tool` if you want readable output.

### Step 1. FastAPI deployed (row A2)

```bash
curl -sS -i --max-time 120 "$RENDER/health"
```

Expected: HTTP 200 and body `{"status":"ok","busy":false}`.

### Step 2. Python 3.12 (row A3)

```bash
curl -sS --max-time 30 "$RENDER/probe/info"
```

Read `python_version`. It must start with `3.12.` (`render.yaml` pins `3.12.16`). Also record `platform` and `sys_platform`. Cross-check the Render build log shows the same version.

### Step 3. Passing subprocess (row A4)

```bash
curl -sS --max-time 60 -X POST "$RENDER/probe/pass"
```

Expected: HTTP 200, `outcome` `"pass"`, `exit_code` 0, `as_expected` true, `timed_out` false. Record `elapsed_s`.

### Step 4. Failing subprocess (row A5)

```bash
curl -sS --max-time 60 -X POST "$RENDER/probe/fail"
```

Expected: HTTP 200, `outcome` `"fail"`, `exit_code` 1, `as_expected` true. A failing test is a PASS for this row. Record `elapsed_s`.

### Step 5. Timeout enforcement (row A6)

```bash
curl -sS --max-time 60 -X POST "$RENDER/probe/timeout"
```

Expected: HTTP 200, `outcome` `"timeout"`, `timed_out` true, `termination` `"sigterm"` or `"sigkill"` (not `"termination_failed"`), `child_reaped` true, `process_group_gone` true, `as_expected` true, `elapsed_s` about 5 to 7 (well below the 60 s the fixture sleeps).

Concurrency check (belongs to row A6, evidence that a second request cannot start while one runs). In terminal 1:

```bash
curl -sS --max-time 60 -X POST "$RENDER/probe/timeout"
```

Within 5 seconds, in terminal 2:

```bash
curl -sS -i --max-time 30 -X POST "$RENDER/probe/pass"
```

Expected in terminal 2: HTTP 409 with body `{"detail":{"error":"busy"}}`. Terminal 1 still finishes with `"outcome":"timeout"`. Afterwards `curl -sS "$RENDER/health"` must show `"busy":false`.

### Step 6. Temp-dir creation and cleanup (row A7)

In the JSON of steps 3, 4 and 5, check `"temp_dir_removed": true`. The probe creates a `gp-probe-*` directory, copies the fixture into it, and removes it before it responds. Render Free has no shell, so this flag (plus `process_group_gone` true) is the available evidence. Record all three values. Any `false` is a FAIL.

### Step 7. Peak memory and elapsed time (row A8)

Each probe response has `elapsed_s` and a `memory` object. The three fields mean different things:

| Field | Meaning | Limit |
|---|---|---|
| `own_process_rss_bytes` / `own_process_peak_rss_bytes` | Current RSS and lifetime peak RSS (`RUSAGE_SELF`) of the uvicorn server process only. | Excludes the pytest subprocess. |
| `child_maxrss_cumulative_bytes` | `RUSAGE_CHILDREN` `ru_maxrss`: the largest RSS of any single reaped descendant since the server started. | Not per call, because it is cumulative since server start and only ever grows. Not an aggregate: it is neither a sum nor a simultaneous peak of server plus subprocess. |
| `aggregate_peak_memory_measured` | Always `false` (legacy field, unchanged). | Refers to exact aggregate RSS, which the probe does not measure. |
| `cgroup` | Added object with cgroup v2 evidence: `current` (instantaneous), `lifetime_peak` (`memory.peak`), `sampled` (polled maximum), `limit`, `events`, containment of server and subprocess, and an `a8` block. | See the cgroup evidence below. |

The aggregate figure comes from one of two sources (Requirement 19.5). Record which one you used.

**Source 1: cgroup v2 evidence in the probe response (no dashboard needed).**

1. Run the three probes (steps 3 to 5). Read `memory.cgroup` in the response of a probe that did not hit the 409 (for example `/probe/pass`, then `/probe/timeout`).
2. Required for A8: `memory.cgroup.status` is `ok`, and `a8.evidence_sufficient` is `true`. That means the server and the subprocess are both verified to be in the measured cgroup, `lifetime_peak.bytes` is readable, `events.value.oom_kill` is 0 and the lifetime peak is below 450,000,000 bytes.
3. Interpretation: `lifetime_peak` is the high-water mark of the whole cgroup (server, all subprocesses, page cache) since the cgroup was created. It is a conservative upper bound for the cgroup lifetime, never an exact per-request value, and never reset by the probe. `sampled.max_current_bytes` is a lower bound from polling and is supporting information only. `current` is one instantaneous reading.
4. If `status` is not `ok` (for example `unsupported` for cgroup v1, `missing`, `inaccessible`, `malformed`, `not_linux`), or `evidence_sufficient` is `false`, read `a8.reasons_insufficient`. The cgroup source is then not measured: do not mark A8 PASS from it. Use Source 2, or record NOT MEASURED. Do not loosen the 450 MB limit.
5. Record the whole `memory.cgroup` object (it contains no host paths), the date, and the git revision deployed. `memory.peak` needs Linux kernel 5.19 or later.

**Source 2: Render dashboard.**

1. Run the three probes (steps 3 to 5) in sequence, then open the service **Metrics** page in the Render dashboard and set the time range to cover the runs.
2. Read the memory graph peak. Record the value, the time range selected, the graph resolution (sampling interval, as the dashboard shows it), and a screenshot path. State that it is a dashboard reading, that it is sampled and can miss a short spike, and that it is a single-deployment measurement.
3. Compare with the provisional 450 MB limit. The Render Free plan is documented as 512 MB (see `deploy/README.md`). Verify the plan size on the dashboard on the day. This row passes if the dashboard peak stays below 450 MB.

A8 passes if either source meets its condition. If the sources disagree, record both and let the human decide.

Also record `elapsed_s` for each probe (from the responses) and the peak `child_maxrss_cumulative_bytes` as a supporting value, labelled as such.

Optional, labelled observed: the latency of the very first request after an idle period. Record it in the notes column only as "observed first-request latency, not a hibernation test". Cold start is not a Gate A requirement (19.3). Gate B covers it (19.6).

### Step 8. CORS configuration (row A9)

The disallowed origin used below is `https://evil.example`. The server allows only origins listed in `GHOSTPROOF_ALLOWED_ORIGINS`, and never `*`.

Configured origin is listed:

```bash
curl -sS "$RENDER/probe/info" | python3 -c 'import sys,json; print(json.load(sys.stdin)["cors_allowed_origins"])'
```

Expected: a list that contains exactly `$PAGES`.

Allowed origin, simple request:

```bash
curl -sS -i -H "Origin: $PAGES" "$RENDER/health" | grep -i '^access-control-allow-origin'
```

Expected: `access-control-allow-origin: <the $PAGES value>`.

Allowed origin, preflight:

```bash
curl -sS -i -X OPTIONS "$RENDER/probe/pass" \
  -H "Origin: $PAGES" -H "Access-Control-Request-Method: POST"
```

Expected: HTTP 200, `access-control-allow-origin` equal to `$PAGES`, and `access-control-allow-methods` listing `POST`.

Disallowed origin, simple request:

```bash
curl -sS -i -H "Origin: https://evil.example" "$RENDER/health"
```

Expected: no `access-control-allow-origin` header in the response. (The body may still return, because CORS is enforced by browsers. The header's absence is the check.)

Disallowed origin, preflight:

```bash
curl -sS -i -X OPTIONS "$RENDER/probe/pass" \
  -H "Origin: https://evil.example" -H "Access-Control-Request-Method: POST"
```

Expected: HTTP 400 (the CORS middleware rejects it) and no `access-control-allow-origin` header.

Record the response header values you saw for all four requests. The browser part of this row is step 10.

## 3. Frontend checks

### Step 9. Public Frontend reachability (row A1)

From a network or device that is not logged in to Cloudflare (a private window or a phone on mobile data):

```bash
curl -sS -I --max-time 30 "$PAGES/"
```

Expected: HTTP 200, `content-type: text/html`. Open `$PAGES` in a browser. The "GhostProof Gate A probe page" heading must appear, and the "Backend base URL" line must show `$RENDER`. If it says `VITE_API_BASE_URL is not set`, fix the Pages build variable and redeploy.

### Step 10. Browser probes and CORS (rows A1, A9)

On the probe page at `$PAGES`, with the browser devtools console and Network tab open:

1. Click the button for each probe (`Run pass`, `Run fail`, `Run timeout`), or use "Run all probes in order".
2. Each section must show a finished result that matches steps 3 to 5.
3. The console must show no CORS errors and the Network tab must show the calls to `$RENDER` as successful (the cross-origin POST triggers a preflight, which must be 200).
4. Record a screenshot path, the browser name and version.

Disallowed-origin blocking is confirmed by the curl checks in step 8 (a browser at an unlisted origin is the same case), not by the page.

## 4. Zero-cost eligibility (row A10)

### Step 11. Zero-cost checks

For both dashboards, capture a screenshot or a dated note and record its path:

1. Render: the service shows plan **Free**, the workspace is on the Hobby (free) plan, one web service, with no database, disk, Key Value or other add-on.
2. Render: no payment method was requested at sign-up and none is on file (Billing page).
3. Cloudflare: the account is on the Free plan, the Pages project uses only static hosting (no Functions, Workers, KV, D1 or R2), no paid add-on is enabled, and no payment method is on file.
4. If either provider required a payment method or showed a paid add-on, record that and mark the row FAIL. Then apply the STOP rule.

## 5. Pass/fail criteria

| Row | Item | PASS when |
|---|---|---|
| A1 | Public Frontend reachability | Step 9 returns 200 from a logged-out client, and the page loads probe results in step 10. |
| A2 | FastAPI deployment | `GET /health` returns 200 with `status` `ok` (step 1). |
| A3 | Python 3.12 | `python_version` starts with `3.12.` (step 2). |
| A4 | Passing subprocess | `/probe/pass` has `outcome` `pass`, `as_expected` true (step 3). |
| A5 | Failing subprocess | `/probe/fail` has `outcome` `fail`, `as_expected` true (step 4). |
| A6 | Timeout enforcement | `/probe/timeout` has `outcome` `timeout`, a `sigterm` or `sigkill` termination, `child_reaped` and `process_group_gone` true, `elapsed_s` under 10, and the 409 check passed (step 5). |
| A7 | Temp-dir create and cleanup | `temp_dir_removed` is true on all three probes (step 6). |
| A8 | Peak memory and elapsed time | Memory and elapsed values are recorded, and either the verified cgroup lifetime peak is below 450,000,000 bytes with `a8.evidence_sufficient` true, or the Render dashboard peak is below 450 MB (step 7). |
| A9 | CORS | Allowed origin gets the header and a 200 preflight, disallowed origin gets no header and a 400 preflight, and the browser console has no CORS errors (steps 8 and 10). |
| A10 | Zero-cost eligibility | Both dashboards show Free, no payment method, and no paid add-on (step 11). |

Gate A passes only if all ten rows are PASS and the human has independently checked the hosted evidence. A row that cannot be measured is not a PASS.

## 6. Reproduce the local check (not hosted evidence)

The local run starts the same probe (on macOS the cgroup object reports `not_linux`, so local runs never produce cgroup evidence) on `127.0.0.1` on a free port chosen at run time, and checks all probe outcomes, 409, the CORS headers for a listed and an unlisted origin, the allowed-origin preflight and temp-dir cleanup. It writes `docs/feasibility/gate-a-local.json`, which is labelled as a local result. It does not prove anything about Render or Cloudflare, and its values must not be copied into the hosted results table.

The local frontend check (`frontend/scripts/gate-a-local.sh`, run the same way with `source scripts/env.sh`) builds the probe page, serves it with `vite preview` and starts the probe, both on free ports chosen at run time. It writes `docs/feasibility/gate-a-frontend-local.txt`, which also records the disallowed-origin preflight (400). It uses no real browser, so it does not prove browser CORS behaviour. It is also not hosted evidence.

```bash
/bin/bash -c 'cd <path-to-repo-root> && source scripts/env.sh && cd "$GP_ROOT" && .venv/bin/python scripts/gate_a_local.py'
```

To run the probe by hand locally:

```bash
/bin/bash -c 'cd <path-to-repo-root> && source scripts/env.sh && cd "$GP_ROOT" && GHOSTPROOF_ALLOWED_ORIGINS=http://localhost:5173 .venv/bin/python -m uvicorn probe.app:app --host 127.0.0.1 --port 8001 --workers 1'
```

Then run the section 2 commands with `RENDER=http://127.0.0.1:8001` and `PAGES=http://localhost:5173`. The local `sys_platform` can be `darwin`, where memory values are bytes from macOS `ru_maxrss`. On Render they come from Linux.

Note: `gate-a-local.json` and `gate-a-frontend-local.txt` were captured before the pipe-closing correction. `_run_probe` now closes the child's stdout/stderr pipes after the child is reaped, which removes the unclosed-pipe `ResourceWarning`s. Response fields and probe behaviour are unchanged. These captures were not regenerated.

Known warnings / deferred: pytest reports a Starlette deprecation warning about using `httpx` with `starlette.testclient` (suggests `httpx2`). It is test-only, and dependencies are intentionally left unchanged.

## 7. After the run

1. The human fills `docs/feasibility/gate-a-results.md` (date, measured values, evidence paths) for every row.
2. If every row is PASS, the human records the Gate A decision in that file. If any row is FAIL, follow the STOP rule above.

## Evidence sanitization and known limitations

- **Sanitization.** Before the first commit, the macOS temporary-directory prefix inside captured pytest output in `gate-a-local.json` and `gate-a-frontend-local.txt` was replaced with `<TMPDIR>` (one occurrence per file), and two personal absolute paths in this document were replaced with `<path-to-repo-root>`. Outcomes, exit codes, timings and all other measured values were not changed. The JSON file still parses.
- **Reader-thread cleanup limitation (probe).** In `probe/app.py`, `_run_probe` closes the child's stdout and stderr pipes only after the capture threads finish or after a 1-second join. If a reader thread is still alive after that wait, that pipe is left open and no error is raised. The daemon reader ends at end-of-file once the process group has been killed, so the pipe is released then, not at the point `_run_probe` returns. Descriptors are therefore not guaranteed to be closed at return in that rare case. No test covers this path.
