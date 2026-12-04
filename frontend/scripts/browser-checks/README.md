# Browser checks

These scripts drive a real Chrome through `puppeteer-core`, run `axe-core`, and measure layout, contrast, keyboard behaviour and motion. They are not part of `npm test` and add no dependency to the project. Install the tools in a temporary folder:

```bash
mkdir /tmp/gp-tools && cd /tmp/gp-tools && npm init -y && npm i puppeteer-core axe-core wcag-contrast
cp <repo>/frontend/scripts/browser-checks/*.mjs .
```

Serve the production build (`npm run build`, then `npx vite preview`) and run each script with `APP_URL=<preview url>`, for example `APP_URL=http://localhost:4173/ node check.mjs`. The scripts expect Google Chrome at `/Applications/Google Chrome.app` (edit `CHROME` for another path). `live.mjs` also needs a local Backend and a build made with `VITE_API_BASE_URL` set to it. Recorded results are in `docs/ui-verification/`.
