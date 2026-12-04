import puppeteer from "puppeteer-core";
const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const BASE = process.env.APP_URL;
const browser = await puppeteer.launch({ executablePath: CHROME, headless: "new", args: ["--no-sandbox"] });
const results = {};
for (const [w, h, tabs] of [[1440, 900, ["Evidence Flow", "Provenance", "Tables", "Limitations"]], [390, 844, ["Code", "Realities", "Flow", "More"]]]) {
  const page = await browser.newPage();
  await page.setViewport({ width: w, height: h });
  await page.goto(BASE, { waitUntil: "networkidle0" });
  await page.waitForSelector(".dna button.cell");
  const pairs = new Map(); const nonText = new Map();
  for (const tab of tabs) {
    await page.evaluate((n) => [...document.querySelectorAll("[role=tab]")].find((b) => b.textContent === n)?.click(), tab);
    if (w === 1440) { await page.keyboard.press("m").catch(() => {}); }
    await new Promise((r) => setTimeout(r, 150));
    const found = await page.evaluate(() => {
      const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
      const parse = (s) => { const m = s.match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(",").map(Number); return { c: p.slice(0, 3), a: p[3] ?? 1 }; };
      const bgOf = (el) => { for (let e = el; e; e = e.parentElement) { const b = parse(getComputedStyle(e).backgroundColor); if (b && b.a > 0.99) return b.c; } return [18, 19, 21]; };
      const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
      const hex = (c) => "#" + c.map((v) => v.toString(16).padStart(2, "0")).join("");
      const text = [], nt = [];
      const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      for (let n = walker.nextNode(); n; n = walker.nextNode()) {
        if (!n.textContent.trim()) continue;
        const el = n.parentElement; const r = el.getBoundingClientRect(); if (r.width === 0 || r.height === 0) continue;
        if (el.closest(".sr-only, .skip")) continue;
        const cs = getComputedStyle(el); const fg = parse(cs.color).c; const bg = bgOf(el);
        text.push([hex(fg), hex(bg), ratio(fg, bg), cs.fontSize]);
      }
      for (const el of document.querySelectorAll("button, select, fieldset.seg")) {
        const r = el.getBoundingClientRect(); if (r.width === 0) continue;
        const cs = getComputedStyle(el); const bc = parse(cs.borderTopColor); if (!bc || cs.borderTopStyle === "none") continue;
        let parent = el.parentElement; const bg = bgOf(parent);
        nt.push([hex(bc.c), hex(bg), ratio(bc.c, bg), el.className || el.tagName]);
      }
      return { text, nt };
    });
    for (const [f, b, r, fs] of found.text) { const k = `${f} on ${b}`; const o = pairs.get(k) ?? { ratio: r, count: 0, font: fs }; o.count++; pairs.set(k, o); }
    for (const [f, b, r, c] of found.nt) { const k = `${f} on ${b}`; const o = nonText.get(k) ?? { ratio: r, count: 0, sample: c }; o.count++; nonText.set(k, o); }
  }
  results[w] = { text: [...pairs].map(([k, v]) => ({ pair: k, ratio: +v.ratio.toFixed(2), count: v.count })).sort((a, b) => a.ratio - b.ratio), nonText: [...nonText].map(([k, v]) => ({ pair: k, ratio: +v.ratio.toFixed(2), count: v.count })).sort((a, b) => a.ratio - b.ratio) };
  await page.close();
}
await browser.close();
console.log(JSON.stringify(results, null, 1));
