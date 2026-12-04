# Release readiness (updated 2026-12-04 after the Gate B decision)

An agent prepared this page from files and public pages. It sends no request to the hosted Backend. The Gate B decision was made by the project owner (PASS with documented exceptions, 2026-12-04). The video and the Devpost submission are human tasks and are not done here.

## Frozen and preserved

| Item | State |
|---|---|
| Production Frontend | `de60313` (Cloudflare Pages). Code unchanged since `32243f2`. Later commits are documentation only. |
| Measured Backend | `36a5c8baf842f65480332184b6d5408a7686d1fd` (Render Free). `autoDeployTrigger` is off, so pushes do not redeploy it. |
| Engine, Backend, Fixture, contracts, recorded report | Unchanged. Evidence_Hash `31c51b18b3f4172d98e1a1aed332df079a9b56c4276609a756e42c5077cd1ecb`. |
| Gate B evidence | `docs/feasibility/gate-b-hosted-evidence/` (agent run, 2026-12-04) and `docs/feasibility/gate-b-historical-observations-0c2b723.md` (historical), both preserved. |

## Verified

| Check | Result | Source |
|---|---|---|
| Local and remote Git agree | `main` equals `origin/main` before this documentation commit | `git status -sb` |
| Repository is public | yes, not a fork, not archived | GitHub API |
| Open-source license | MIT, detected by GitHub (`spdx_id` MIT) | `LICENSE` |
| `.kiro/` committed | `specs/ghostproof-mvp/` (requirements, design, tasks, config) and `steering/` (4 files). Not ignored (`.gitignore` excludes only `tasks.meta.json`). | `git ls-files .kiro` |
| No activated hook | no `.kiro/hooks/` directory. The proposal is `docs/kiro-hook-proposal.md`. | file listing |
| No secrets or personal paths | no token patterns, key files or `.env` files tracked; no home-directory paths in tracked text (one test string aside) | `git grep` |
| CI | green on `de60313` (both jobs) | GitHub Actions |
| Public application | `https://ghostproof.pages.dev` returns 200 and serves the `de60313` build | static request only |
| Production smoke, 1440 and 390 px | headline, 3 of 6 and 6 of 6, provenance, scope, guided entry, trace; no page errors; only the two approved read-only Backend requests | `docs/ui-verification/production-smoke-32243f2.json` |
| Production accessibility | axe-core 0 violations at six widths, overflow 0 | `docs/ui-verification/production-axe-and-layout-32243f2.json` |
| Tests | 532 Python tests collected; 39 Frontend tests passed; evidence integrity check passed (last run at `32243f2`) | CI and local runs |
| Documentation | README, `docs/architecture.md`, `docs/limitations.md`, `docs/threat-model.md`, `docs/reproducibility.md`, `docs/verification-matrix.md`, `docs/submission/*` | repository |

## Gate B decision (owner, 2026-12-04)

PASS with documented exceptions. Details: `docs/feasibility/gate-b-results.md`. Task 17.2 and 17.3 are ticked in `tasks.md`; no runtime default was changed (`docs/limits.md`).

## Not measured, not claimed (owner accepted)

| Item | Reason |
|---|---|
| Cold-start time and recovery after hibernation (19.6) | Hibernation could not be established (first request took 1.10 s). The reason is recorded, as Requirement 19.6 allows. |
| Frontend reachability while the Backend is in confirmed hibernation (19.10) | Not observed on production. Partial in the matrix. |
| Health wait (90 s) and report retention budget (25 MiB, from the design) | No measurement. Not claimed as validated. |
| Zero-cost re-check | Confirmed by the owner. No capture is stored in the repository. |
| Chrome version and console output of the browser live run | Not supplied. |
| Browsers other than Chrome, screen reader testing | Not done. WCAG 2.2 AA stays a target. |

## Still open (human)

| Item | Note |
|---|---|
| ~~Demo video and its link~~ | Done: https://youtu.be/zJtd5dulldg, linked in the README and Devpost text. |
| ~~Devpost form~~ | Submitted by the owner: https://devpost.com/software/ghostproof-trust-beyond-tests. The submission confirmation is not in the repository. |

## Deadline note

The plan's internal cutoff (Dec 4, 10:00 PM IST, 16:30 UTC) has passed. The official deadline in the plan is Dec 5, 03:30 IST (Dec 4, 22:00 UTC). Check the Devpost page for the current time and rules.

## Deferred

Running a repository you own, more fixtures, Ghost Replay, Evidence Chain, Detection Matrix, test-file differences and K4 to K6 are deferred until after submission.

## Submission sprint (video and Devpost)

1. Do the zero-cost dashboard check (a few minutes, no hosted request to the Backend). It is the only outstanding mandatory Gate B item.
2. Record the video from `docs/submission/demo-walkthrough.md`. Opening the page wakes the Backend, which no longer matters unless you still plan a cold-start attempt.
3. Put the video link in `README.md` (line "Demo video") and in `docs/submission/devpost.md`.
4. Paste `docs/submission/devpost.md` into the Devpost form. Check the Gate B sentence still matches what you decided. Add `docs/submission/kiro-usage.md` and `docs/architecture.md` links if the form has a place for them.
5. Confirm eligibility, category and the current deadline on the Devpost page. Submit and save the confirmation.
