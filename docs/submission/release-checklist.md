# Release and submission checklist (human-controlled)

Nothing here is done by an agent. Tick items only when you have done and seen them. Gate B and the final release acceptance stay with the project owner.

## 1. Confirm the production deployment

- [ ] `git log -1 origin/main` shows the commit you intend to ship.
- [ ] Render service: build command, start command and health check path match `render.yaml` (exact commands in `docs/feasibility/gate-b.md`, step 1). Plan is Free. No add-on.
- [ ] `GHOSTPROOF_ALLOWED_ORIGINS` is exactly `https://ghostproof.pages.dev`.
- [ ] Manual Deploy of the latest commit succeeded. Note the commit.
- [ ] Cloudflare Pages production build is on the same commit and succeeded. `VITE_API_BASE_URL` is the Render URL.

## 2. Gate B (measure, then decide)

- [ ] Run `.venv/bin/python scripts/gate_b.py --base-url https://ghostproof-backend-rhmi.onrender.com --out-dir gate-b-hosted`.
- [ ] Do the manual steps 6 to 10 in the order given in `docs/feasibility/gate-b-manual-runbook.md` (cold start and recovery first, then the browser live run, then, after a second idle window, the Frontend while the Backend sleeps; the zero-cost re-check in between). Opening the Pages URL wakes the Backend, so it must not happen inside an idle window.
- [ ] Fill `docs/feasibility/gate-b-results.md` with real values and the evidence paths. Keep `docs/feasibility/gate-b-historical-observations-0c2b723.md` separate and labelled historical.
- [x] The 61.41 s run is accepted as a documented target deviation (owner, 2026-12-04, conditional on the zero-cost re-check). Gate B itself is not decided.
- [ ] Classify any other deviation yourself. The 63 s run against the 60 s design target is a **target deviation** until you decide otherwise. Mandatory limits are the Execution_Timeout, the Run_Deadline, the 450,000,000 byte memory limit with sufficient cgroup evidence, the 409 check, hosted-versus-CLI `identical`, and zero cost.
- [x] Gate B decision recorded by the owner on 2026-12-04: PASS with documented exceptions (`docs/feasibility/gate-b-results.md`).
- [x] Task 17.3: the owner retained the existing defaults. `docs/limits.md` records them without claiming unmeasured limits are validated. No code change.

## 3. After Gate B, update the documents

- [x] README "Measured values" updated with the recorded values, date, revision and single-deployment caveat.
- [x] `scripts/build_verification_matrix.py`: change the "Pending (Gate B)" entries (19.4 to 19.7, 19.9, parts of 15.1, 19.10, 20.3, 20.4) to the evidence you recorded, then run it and commit `docs/verification-matrix.md`. A test fails if the file is stale.
- [x] `docs/submission/devpost.md`: Gate B statements filled (the video link remains).

## 4. Release acceptance

- [ ] CI is green on the final commit: https://github.com/ankitks1209/ghostproof/actions
- [ ] Repository is public, MIT license present, `.kiro/` committed (specs and steering), no secrets (`git log -p` search for tokens if in doubt).
- [ ] The hook in `docs/kiro-hook-proposal.md` is **not** in `.kiro/hooks/` unless you chose to activate it.
- [ ] Confirm the public URL loads the recorded evidence with the Backend awake and asleep.
- [ ] Review the rendered design once yourself. Confirm or change the `bone-2` value (`docs/ui-design.md`, section 1).

## 5. Submission

- [x] Video recorded (2:43.9) and published: https://youtu.be/zJtd5dulldg. Linked in the README and in `docs/submission/devpost.md`.
- [x] Devpost form completed by the owner: https://devpost.com/software/ghostproof-trust-beyond-tests.
- [x] Submitted by the owner to Kiroween 2026 on 2026-12-04 (UTC), before the official deadline of Dec 5, 03:30 IST, as reported by the owner. The earlier internal cutoff (Dec 4, 10:00 PM IST) had passed.
- [ ] Save the submission confirmation. Not recorded here: the repository holds no confirmation and the agent has not seen it. Keep it outside the repository.
