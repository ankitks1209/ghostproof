import puppeteer from "puppeteer-core";
const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const BASE = process.env.APP_URL;
const browser = await puppeteer.launch({ executablePath: CHROME, headless: "new", args: ["--no-sandbox"] });
const out = [];
const cases = [[390, 844, ["Code", "Realities", "Flow", "More"]], [768, 1024, ["Source", "Inspector", "Evidence Flow", "Provenance", "Tables", "Limitations"]], [1024, 768, ["Evidence Flow", "Tables"]]];
for (const [w, h, tabs] of cases) {
  const page = await browser.newPage();
  await page.setViewport({ width: w, height: h });
  await page.goto(BASE, { waitUntil: "networkidle0" });
  await page.waitForSelector(".dna button.cell");
  for (const t of tabs) {
    await page.evaluate((n) => [...document.querySelectorAll("[role=tab]")].find((b) => b.textContent === n)?.click(), t);
    await new Promise((r) => setTimeout(r, 120));
    const m = await page.evaluate(() => ({ overflowX: document.documentElement.scrollWidth - innerWidth }));
    out.push({ w, tab: t, ...m });
    await page.screenshot({ path: `/tmp/gp-shots/tab-${w}-${t.replace(/ /g, "_")}.png`, fullPage: false });
  }
  if (w === 1024) { await page.evaluate(() => [...document.querySelectorAll("button")].find((b) => b.textContent === "Files").click()); await new Promise((r) => setTimeout(r, 120)); out.push({ w, tab: "files drawer", drawer: await page.evaluate(() => !!document.querySelector(".drawer")) }); await page.keyboard.press("Escape"); out.push({ w, tab: "drawer closed by Esc", closed: await page.evaluate(() => !document.querySelector(".drawer")) }); }
  await page.close();
}
await browser.close();
console.log(JSON.stringify(out));
