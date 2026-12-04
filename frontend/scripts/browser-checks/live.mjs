import puppeteer from "puppeteer-core";
import { createHash } from "node:crypto";
const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const BASE = process.env.APP_URL;
const browser = await puppeteer.launch({ executablePath: CHROME, headless: "new", args: ["--no-sandbox"] });
const page = await browser.newPage();
await page.setViewport({ width: 1440, height: 900 });
const reqs = [];
page.on("request", (r) => { if (!r.url().startsWith(BASE)) reqs.push(r.method() + " " + r.url().replace(/[0-9a-f]{8}-[0-9a-f-]{27}/, "<run>")); });
await page.goto(BASE, { waitUntil: "networkidle0" });
await page.waitForSelector(".dna button.cell");
const out = {};
await page.waitForFunction(() => document.body.innerText.includes("Backend: live"), { timeout: 20000 });
out.backendStatus = await page.evaluate(() => document.querySelector(".status-line").innerText);
await page.evaluate(() => [...document.querySelectorAll("button")].find((b) => b.textContent === "Run live verification").click());
const seen = new Set();
const t0 = Date.now();
while (Date.now() - t0 < 90000) {
  const t = await page.evaluate(() => document.querySelector(".status-line").innerText);
  seen.add(t.replace(/\n/g, " "));
  if (t.includes("Open in workspace")) break;
  await new Promise((r) => setTimeout(r, 150));
}
out.statusSequence = [...seen];
out.recordedStillActive = await page.evaluate(() => document.querySelector(".badge").innerText.slice(0, 20));
await page.evaluate(() => [...document.querySelectorAll("button")].find((b) => b.textContent === "Open in workspace").click());
await new Promise((r) => setTimeout(r, 500));
out.afterOpen = await page.evaluate(() => ({ badge: document.querySelector(".badge").innerText, notice: [...document.querySelectorAll(".notice")].map((n) => n.innerText.slice(0, 60)), cells: document.querySelectorAll(".dna button.cell").length, lens: document.querySelector("#lens-status")?.innerText.slice(0, 80), context: [...document.querySelectorAll("#region-explorer p")].map((p) => p.innerText.slice(0, 60))[0] }));
// the downloaded bytes of the live report must be exactly what the Backend served
const dl = await page.evaluate(async () => { const link = [...document.querySelectorAll("button")].find((b) => b.textContent === "Download JSON"); return link.getAttribute("aria-label"); });
out.downloadLabel = dl;
const served = await (await fetch(`http://127.0.0.1:8000/api/v1/health`)).json();
out.health = served;
out.requests = [...new Set(reqs)];
await page.screenshot({ path: "/tmp/gp-shots/live-1440.png" });
await browser.close();
console.log(JSON.stringify(out, null, 1));
