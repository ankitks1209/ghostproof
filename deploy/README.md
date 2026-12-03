# Deployment steps for Gate A (human-run)

Agents prepare these files. A human performs the steps, in this order. Nothing here is deployed automatically. Facts are "per docs on 2026-12-03" and linked to their sources.

Files:

- `render.yaml` (repo root): Render Blueprint for the Backend, free plan, currently starting the Gate A probe.
- `deploy/cloudflare-pages.md`: Cloudflare Pages settings for the Frontend.

## Ordered steps

1. **Create the public GitHub repository. Requires separate human approval.** Agents must not create the repository, add a remote, or push. Render and Cloudflare Pages both deploy from a Git repository, so nothing below can start before this step.
2. **Connect Render.**
   1. Sign up at Render with the free Hobby workspace. Do not add a payment method unless Render requires one, and if it does, stop and record that as a Gate A finding (see "Verify" below).
   2. New, Blueprint, select the repository. Render reads `render.yaml` from the repo root.
   3. Confirm the dashboard shows one web service on the **Free** plan, with no database, disk, or add-on.
   4. When prompted for `GHOSTPROOF_ALLOWED_ORIGINS`, enter a placeholder (for example `http://localhost:5173`). The real value is set in step 4.
   5. Deploy manually (the Blueprint sets `autoDeployTrigger: "off"`). Note the service URL, for example `https://ghostproof-backend.onrender.com`, and check `<URL>/health`.
3. **Connect Cloudflare Pages.** Follow `deploy/cloudflare-pages.md`: root directory `frontend`, build command `npm run build`, output `dist`, `NODE_VERSION`, and `VITE_API_BASE_URL` set to the Render URL from step 2. Free plan only. Note the production `*.pages.dev` URL.
4. **Set environment variables.**
   - Render: set `GHOSTPROOF_ALLOWED_ORIGINS` to the Pages production URL (scheme and host, no trailing slash). Saving an env var restarts the service. Confirm `PYTHON_VERSION` shows `3.12.16`.
   - Cloudflare Pages: confirm `VITE_API_BASE_URL` and `NODE_VERSION`, then trigger a new Pages deployment so the build picks them up.
5. **Run Gate A** following `docs/feasibility/gate-a.md` (written in task 1.5), and record measured values in `docs/feasibility/gate-a-results.md`. If any item fails, stop and ask for a human hosting decision (Requirement 19.8).

## Free-tier facts (per docs on 2026-12-03)

Render ([Deploy for Free](https://render.com/docs/free)):

- A Free web service spins down after 15 minutes without inbound traffic and takes about one minute to spin up again.
- Free web services have an ephemeral filesystem, no persistent disks, a single instance, and no shell access. Render may restart them at any time.
- Workspaces get 750 Free instance hours per month. When used up, Free web services are suspended until the next month.
- Compute plan `free` is 0.1 CPU and 512 MB RAM ([Deploy for Free, glossary](https://render.com/docs/free)). This is relevant to the provisional 450 MB limit, which Gate A measures.
- If outbound bandwidth is exhausted, Render bills a supplementary amount, but if no payment method is on file, it suspends Free services instead. If build pipeline minutes run out with no payment method, new builds are disabled. This means that adding a payment method creates a path to charges, so leave it off.
- `PYTHON_VERSION` must be fully qualified, for example `3.12.16` ([Setting Your Python Version](https://render.com/docs/python-version)).
- Blueprint fields used (`plan`, `healthCheckPath`, `autoDeployTrigger`, `envVars` with `sync: false`) are from the [Blueprint YAML reference](https://render.com/docs/blueprint-spec).

Cloudflare Pages: see `deploy/cloudflare-pages.md`.

## Verify (the human must confirm these, because docs did not settle them)

- **Render payment method.** The [first-deploy tutorial](https://render.com/docs/your-first-deploy) says it uses free resources and "no payment is required", and the Free docs describe the "haven't added a payment method" case. The reviewed pages did not state outright that account sign-up never asks for a card. Confirm at sign-up. If a card is required, record it as a Gate A zero-cost finding and decide before continuing.
- **Render plan name on screen.** The Blueprint says `plan: free`. Confirm the created service shows Free, and confirm the workspace stays on the Hobby plan (the Render pricing page lists the workspace plans separately from compute plans).
- **Python 3.12.16 availability on Render.** The docs say any released version from 3.7.3 onward works. Confirm the build log shows 3.12.16. If it fails, use the nearest 3.12.x that the log accepts and update `render.yaml`.
- **Cloudflare account.** See the "Not verified" list in `deploy/cloudflare-pages.md`.
- **Probe module.** The start command expects `probe/app.py` (task 1.2) with a `GET /health` route (for the health check) and CORS read from `GHOSTPROOF_ALLOWED_ORIGINS`. If task 1.2 uses other names, `render.yaml` must be adjusted. The build installs only `requirements/runtime.txt` and `requirements/backend.txt`, so the probe must not import development-only packages.
