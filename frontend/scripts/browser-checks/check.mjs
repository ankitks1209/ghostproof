import puppeteer from "puppeteer-core";
import { readFileSync, mkdirSync } from "node:fs";
const axeSrc = readFileSync("/tmp/gp-tools/node_modules/axe-core/axe.min.js", "utf8");
const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
mkdirSync("/tmp/gp-shots", { recursive: true });
const BASE = process.env.APP_URL;
const widths = [[1440, 900], [1280, 800], [1024, 768], [900, 800], [768, 1024], [390, 844]];
const browser = await puppeteer.launch({ executablePath: CHROME, headless: "new", args: ["--no-sandbox"] });
const report = [];
for (const [w, h] of widths) {
  const page = await browser.newPage();
  await page.setViewport({ width: w, height: h, deviceScaleFactor: 1 });
  const errors = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
  const requests = [];
  page.on("request", (r) => requests.push(r.url()));
  await page.goto(BASE, { waitUntil: "networkidle0" });
  await page.waitForSelector(".dna button.cell", { timeout: 15000 });
  await page.screenshot({ path: `/tmp/gp-shots/workbench-${w}.png` });
  const metrics = await page.evaluate(() => {
    const out = {};
    out.overflowX = document.documentElement.scrollWidth - window.innerWidth;
    const cells = [...document.querySelectorAll(".dna button.cell")].map((b) => b.getBoundingClientRect());
    out.dnaMin = Math.min(...cells.map((r) => Math.min(r.width, r.height)));
    const small = [];
    for (const el of document.querySelectorAll("button, select, summary, a[href], input[type=radio], input[type=checkbox]")) {
      const r = el.getBoundingClientRect();
      if (r.width === 0 || r.height === 0) continue;
      const target = el.tagName === "INPUT" ? el.closest("label")?.getBoundingClientRect() ?? r : r;
      small.push([el.tagName + ":" + (el.textContent || el.getAttribute("aria-label") || "").trim().slice(0, 30), Math.round(Math.min(target.width, target.height))]);
    }
    out.smallestControls = small.sort((a, b) => a[1] - b[1]).slice(0, 4);
    out.fonts = [...document.fonts].filter((f) => f.status === "loaded").map((f) => f.family + " " + f.weight + " " + f.style);
    out.title = document.title;
    return out;
  });
  await page.addScriptTag({ content: axeSrc });
  const axe = await page.evaluate(async () => {
    const r = await axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa", "best-practice"] } });
    return r.violations.map((v) => ({ id: v.id, impact: v.impact, count: v.nodes.length, help: v.help, sample: v.nodes[0].target.join(" ") }));
  });
  const external = requests.filter((u) => !u.startsWith(BASE));
  report.push({ w, h, errors, metrics, axe, external });
  await page.close();
}
await browser.close();
console.log(JSON.stringify(report, null, 1));
