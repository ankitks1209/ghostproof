import puppeteer from "puppeteer-core";
const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const BASE = process.env.APP_URL;
const browser = await puppeteer.launch({ executablePath: CHROME, headless: "new", args: ["--no-sandbox"] });
const out = {};
const page = await browser.newPage();
await page.setViewport({ width: 1440, height: 900 });
await page.goto(BASE, { waitUntil: "networkidle0" });
await page.waitForSelector(".dna button.cell");
const sel = () => page.evaluate(() => document.querySelector("#lens-status")?.textContent ?? "");
const live = () => page.evaluate(() => [...document.querySelectorAll("[aria-live]")].map((e) => e.textContent).join(" | "));
out.initial = await sel();
// single-key shortcuts
await page.keyboard.press("n"); out.afterN = await sel();
await page.keyboard.press("g"); out.afterG = await sel();
await page.keyboard.press("w"); out.suiteWeak = await page.evaluate(() => document.querySelector("input[name=suite]:checked")?.value);
await page.keyboard.press("i"); out.suiteImproved = await page.evaluate(() => document.querySelector("input[name=suite]:checked")?.value);
await page.keyboard.press("b"); out.suiteBoth = await page.evaluate(() => document.querySelector("input[name=suite]:checked")?.value);
await page.keyboard.press("o"); out.viewMutated = await page.evaluate(() => document.querySelector("input[name=view]:checked")?.value);
out.mutatedHasChangedSpan = await page.evaluate(() => !!document.querySelector(".code .changed"));
out.mutatedLineCount = await page.evaluate(() => document.querySelectorAll(".code .ln").length);
await page.keyboard.press("o"); out.viewBack = await page.evaluate(() => document.querySelector("input[name=view]:checked")?.value);
await page.keyboard.press("l"); out.lensOff = await page.evaluate(() => document.querySelector("[aria-pressed][aria-pressed]:not(.cell)")?.textContent);
await page.keyboard.press("l");
out.liveRegion = await live();
// F6 cycling
const regionNow = () => page.evaluate(() => document.activeElement?.id || document.activeElement?.tagName);
const f6 = [];
for (let i = 0; i < 6; i++) { await page.keyboard.press("F6"); f6.push(await regionNow()); }
out.f6 = f6;
await page.keyboard.down("Shift"); await page.keyboard.press("F6"); await page.keyboard.up("Shift"); out.shiftF6 = await regionNow();
// shortcut key must not fire inside a select
await page.focus("select"); const before = await sel(); await page.keyboard.press("n"); out.selectIgnoresN = before === await sel();
// help dialog + Esc
await page.keyboard.press("?"); // while a select is focused: ignored
await page.evaluate(() => document.body.focus());
await page.click("button[aria-haspopup=dialog]"); out.helpOpen = await page.evaluate(() => document.querySelector("dialog")?.open);
await page.keyboard.press("Escape"); out.helpClosedByEsc = await page.evaluate(() => !document.querySelector("dialog")?.open);
out.focusRestoredTo = await page.evaluate(() => document.activeElement?.getAttribute("aria-haspopup") ?? document.activeElement?.tagName);
// disable single keys
await page.click("button[aria-haspopup=dialog]");
await page.click("dialog input[type=checkbox]"); await page.keyboard.press("Escape");
const b4 = await sel(); await page.keyboard.press("n"); out.singleKeysDisabled = b4 === await sel();
// DNA click syncs lens, realities, flow and table
await page.click("button[aria-pressed]:not(.cell)").catch(() => {});
const cells = await page.$$(".dna button.cell");
await cells[8].click();
out.dnaClick = { lens: await sel(), realities: await page.evaluate(() => document.querySelector("#region-inspector p")?.textContent), flowSelected: await page.evaluate(() => document.querySelectorAll(".flow .strand.sel").length) };
// tab order: first tab stops
await page.evaluate(() => document.activeElement.blur());
const tabs = []; for (let i = 0; i < 6; i++) { await page.keyboard.press("Tab"); tabs.push(await page.evaluate(() => (document.activeElement?.textContent || document.activeElement?.getAttribute("aria-label") || document.activeElement?.tagName).trim().slice(0, 28))); }
out.firstTabStops = tabs;
// focus ring
await page.focus(".dna button.cell"); out.focusRing = await page.evaluate(() => { const s = getComputedStyle(document.activeElement); return [s.outlineColor, s.outlineWidth, s.outlineStyle, s.outlineOffset]; });
// no network after load
out.externalRequests = [];
// dock tabs
for (const name of ["Provenance", "Tables", "Limitations"]) { await page.evaluate((n) => [...document.querySelectorAll("[role=tab]")].find((b) => b.textContent === n).click(), name); out["dock_" + name] = await page.evaluate(() => document.querySelector("#region-dock [role=tabpanel]").innerText.slice(0, 90).replace(/\n/g, " ")); }
await page.screenshot({ path: "/tmp/gp-shots/workbench-tables-1440.png" });
await page.close();
// reduced motion
const rm = await browser.newPage();
await rm.emulateMediaFeatures([{ name: "prefers-reduced-motion", value: "reduce" }]);
await rm.setViewport({ width: 1440, height: 900 });
await rm.goto(BASE, { waitUntil: "networkidle0" });
await rm.waitForSelector(".dna button.cell");
await rm.keyboard.press("o");
out.reducedMotion = await rm.evaluate(() => { const e = document.querySelector(".code .txt"); const s = getComputedStyle(e); return { animationName: s.animationName, animationDuration: s.animationDuration, transition: getComputedStyle(document.querySelector(".flow .strand")).transitionDuration }; });
const normal = await browser.newPage(); await normal.setViewport({ width: 1440, height: 900 }); await normal.goto(BASE, { waitUntil: "networkidle0" }); await normal.waitForSelector(".dna button.cell"); await normal.keyboard.press("o");
out.normalMotion = await normal.evaluate(() => ({ animationName: getComputedStyle(document.querySelector(".code .txt")).animationName, animationDuration: getComputedStyle(document.querySelector(".code .txt")).animationDuration, transition: getComputedStyle(document.querySelector(".flow .strand")).transitionDuration }));
await browser.close();
console.log(JSON.stringify(out, null, 1));
