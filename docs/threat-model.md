# Threat model

GhostProof runs the tests of a bundled, human-reviewed Fixture against small, mechanical changes to its code and reports which changes the tests notice. It is built to be reproducible. It is not a place to run code that someone else wrote.

## Trusted computing base (14.6)

The trusted computing base is the **human-reviewed GhostProof release and its bundled Fixtures**: the engine, the CLI, the Backend, the Frontend build, and the files under `ghostproof/fixtures/`. A Run executes only that code and those tests. Nothing a visitor sends can select, add or change what runs.

## What the design does to keep the trusted base small

- **One input.** The Backend accepts a Run request with exactly one field, the Fixture_ID. An unknown ID is rejected with 404. Extra fields and malformed IDs are rejected with 422. No endpoint accepts source code, test code, uploads, repository URLs, paths, shell commands, marker expressions or execution parameters (14.1 to 14.5).
- **Allowlist of files.** A Fixture loads only if every file is listed, every digest matches and no path or symlink leaves the Fixture directory. The check repeats at the start of each Run (1.2 to 1.10).
- **Fixed execution.** Every pytest subprocess gets a fixed argument array, a trusted ini, no third-party plugin autoload, no `conftest.py`, and a short environment allowlist. The Disposable_Copy holds only the Production_Code and the selected suite's tests (8.2 to 8.5).
- **Bounded.** Each Execution has a timeout and the process group is terminated (SIGTERM, then SIGKILL). Output and record sizes are capped. A Run has a deadline. Only one Run is active at a time and a second request gets 409 (8.7, 15.1 to 15.3).
- **Fail closed.** If a child process survives SIGKILL, the Backend keeps the Run slot held until that child exits.
- **No secrets, no database.** The Backend keeps state only in process memory and stores at most five terminal Reports (15.8, 15.10). The deployment uses free tiers and no payment method (20.6).

## Isolation is for repeatability, not security (14.7)

The subprocess and the Disposable_Copy exist so that two Runs start from the same state and a runaway test cannot hold the free server forever. They are **not a security sandbox**. A test process runs as the same operating-system user as the Backend and can read what that user can read, use the network and start processes that leave the process group. This is acceptable only because the tests are reviewed and bundled. Do not add a way to run unreviewed code without a real sandbox.

## Out of scope for the MVP (14.8)

These threats are outside the model. GhostProof does not defend against them and says so.

- **Malicious tests or production code** in a Fixture, including code that escapes its process group, reads files, calls the network or consumes memory until the host kills the Backend.
- **A compromised hosting platform** (Render, Cloudflare Pages, GitHub, or their accounts and build systems).
- **A dishonest repository administrator** who edits the Fixture, the Recorded_Report, the workflow or the history. Digests and CI detect accidental change and make deliberate change visible in review. They cannot prove who changed what.
- **Denial of service.** The single-Run slot and the 409 response keep the free service from being overrun by honest use. A determined client can keep the slot busy.
- **Supply-chain attacks** on pinned dependencies beyond version pinning in `requirements/`.
- **Confidentiality of Reports.** Reports are public evidence about a public Fixture.

## Cross-origin requests are not authorization (14.9)

`GHOSTPROOF_ALLOWED_ORIGINS` makes the Backend send CORS headers only for the listed origins (never `*`). That controls which web pages may read responses in a browser. It does not authenticate anyone, and `curl` or any script ignores it. Execution safety comes from the fixed inputs above, not from CORS.

## What the evidence hash does and does not do

The Evidence_Hash is the SHA-256 of the Canonical_JSON Evidence_Payload. It detects any later change to the measured content. It does not show who made the Report or that the Run really happened. See `docs/limitations.md` and `docs/reproducibility.md` for how anyone can re-run the experiment and compare.

## Residual risks the owner accepts

- A hosted Run uses about 22 pytest subprocesses on a 0.1 CPU free instance. Resource use is bounded but not isolated from the web process.
- The Backend trusts its own environment variables and installed packages.
- Free tiers can change, suspend or sleep without notice.
