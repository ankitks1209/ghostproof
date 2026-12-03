# Cloudflare Pages settings (Frontend)

Hosting configuration for the static Frontend (Requirements 20.1, 20.2, 20.5, 20.6). Nothing here is application code. Facts below are "per Cloudflare docs on 2026-12-03" and are linked to their sources. Zero-cost eligibility is a Gate A item that a human confirms in the Cloudflare dashboard.

## Project settings

Create a **Pages** project connected to the public GitHub repository (Workers & Pages, Create, Pages, Connect to Git). Use the **Free** plan only.

| Setting | Value |
|---|---|
| Production branch | `main` (see "Branches" below) |
| Framework preset | React (Vite), or None with the values below |
| Root directory | `frontend` |
| Build command | `npm run build` |
| Build output directory | `dist` |
| `NODE_VERSION` (build variable) | `24.18.0` |
| `VITE_API_BASE_URL` (build variable) | The Render service URL, for example `https://ghostproof-backend.onrender.com` (no trailing slash) |

Notes:

- The `React (Vite)` preset is documented as `npm run build` with output `dist` ([build configuration](https://developers.cloudflare.com/pages/configuration/build-configuration/)). With root directory `frontend`, `dist` is relative to that directory.
- `npm run build` in `frontend/package.json` runs `tsc --noEmit && vite build`.
- `NODE_VERSION` pins Node to match the local toolchain (24.18.0). The doc lists `NODE_VERSION` as the override variable, with `.nvmrc` and `.node-version` as file alternatives ([build image](https://developers.cloudflare.com/pages/configuration/build-image/)). Without an override, Pages uses its own default, which changes over time. Vite 8 needs a recent Node, so keep the pin.
- Set both variables under **Settings, Variables and Secrets** for the Production environment, and also for the Preview environment if preview builds are enabled. The doc says changes take effect on the next deployment, so trigger a new deployment after editing them ([build configuration](https://developers.cloudflare.com/pages/configuration/build-configuration/)).
- `VITE_API_BASE_URL` is read by Vite at build time (Requirement 20.2). It is public: it ends up in the shipped JavaScript. Never put a secret in it.
- Order matters: the Render URL is only known after the Render service exists. See `deploy/README.md`.

## Branches

Per [branch deployment controls](https://developers.cloudflare.com/pages/configuration/branch-build-controls/):

- Production branch: **Settings, Build, Branch control**. Pages defaults to the first branch you push. Set it explicitly to `main`.
- Preview deployments: the same page offers "All non-Production branches" (default), "None", or "Custom branches". Choose **None** to save builds and avoid preview URLs that the Backend CORS list does not allow. Choose Custom only if a human needs a preview, and then add that preview origin to `GHOSTPROOF_ALLOWED_ORIGINS` on Render, because each preview has a different `*.pages.dev` origin.
- "Enable automatic production branch deployments" can be turned off there if a human wants manual control, matching the `autoDeployTrigger: "off"` choice in `render.yaml`.

## Free plan facts (per docs on 2026-12-03)

Source: [Pages limits](https://developers.cloudflare.com/pages/platform/limits/).

- Free plan builds: 1 build at a time, 500 builds per month, 20-minute build timeout.
- Free plan files per site: 20,000. Maximum single asset: 25 MiB.
- Static asset requests are free and unlimited on free and paid plans ([Pages Functions pricing](https://developers.cloudflare.com/pages/functions/pricing/)).
- Deployments are retained for 30 days, except the 100 most recent and the current production deployment.
- Pages projects per account: 100. There is a temporary limit on creating new projects during an account's first 48 hours.

Not verified by this document, so the human must confirm during Gate A:

- Whether creating the Cloudflare account and a Pages project asks for a payment method. The pages above do not say.
- That the dashboard shows the account on the Free plan, with no paid add-on enabled.
- That Cloudflare is still offering Pages (as opposed to steering new projects to Workers static assets) in the dashboard at the time of setup. The Pages docs reviewed above were current on 2026-11-28, but the dashboard wording may differ.

## No Workers, Functions, or other products

The Frontend is static files only (Requirement 20.1).

- Do not add a `functions/` directory, a Workers script, KV, D1, R2, or Durable Objects. The doc says Functions requests count against the Workers quota, so keeping Functions out avoids any non-static billing path ([Pages Functions pricing](https://developers.cloudflare.com/pages/functions/pricing/)).
- Do not add a `wrangler` config or a `_worker.js`.
- Do not buy a custom domain. The free `*.pages.dev` URL is enough.

## SPA fallback

The MVP Frontend is a single page that has no client-side routes, so no `_redirects` file is needed. If client-side routes are added later: per [Serving Pages](https://developers.cloudflare.com/pages/configuration/serving-pages/), Pages falls back to the root `index.html` for unmatched paths unless a top-level `404.html` exists, so do not add a top-level `404.html`.

## Cross-origin check

The browser calls the Render Backend from the `*.pages.dev` origin, so the Backend must allow that exact origin. Set `GHOSTPROOF_ALLOWED_ORIGINS` on Render to the Pages production URL (scheme and host only, no trailing slash, no path).
