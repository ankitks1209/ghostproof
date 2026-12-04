// Builds the recorded-evidence loader the way Vite bundles it (including the ?raw imports), then checks that the
// bundled report has the exact approved bytes, validates, and that the fixture snapshot verifies. No network.
import { execFileSync } from "node:child_process";
import { mkdtempSync, readdirSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const out = mkdtempSync(join(tmpdir(), "gp-ssr-"));
execFileSync("npx", ["vite", "build", "--ssr", "src/report/recorded.ts", "--outDir", out, "--logLevel", "error"], { stdio: "inherit" });
const file = readdirSync(out).find((n) => n.endsWith(".js"));
const m = await import(pathToFileURL(join(out, file)).href);
const bundled = Buffer.from(m.recordedReportBytes());
const onDisk = readFileSync(new URL("../src/recorded/payment_retry.json", import.meta.url));
const ev = await m.loadRecordedEvidence();
const failures = [];
if (Buffer.compare(bundled, onDisk) !== 0) failures.push("bundled report bytes differ from src/recorded/payment_retry.json");
if (!ev.report.ok) failures.push("bundled report does not validate: " + ev.report.error.message);
else if (Buffer.compare(Buffer.from(ev.report.bytes), onDisk) !== 0) failures.push("loader did not preserve the original bytes");
if (!ev.snapshot || !ev.snapshot.verified) failures.push("bundled snapshot does not verify");
if (failures.length) {
  console.error(failures.join("\n"));
  process.exit(1);
}
console.log("bundled recorded evidence: exact bytes, report valid, snapshot verified");
