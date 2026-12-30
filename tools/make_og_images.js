/* Share images (Open Graph cards) for every page: site/assets/og/<name>.jpg, 1200x630 at 2x.
   Each card is drawn on top of the real YOLO-mode loom (the WebGL threads from yolo.js), so it
   pops in a message thread. Cards hold no numbers, so they never go stale; rerun only when a
   title or the look changes.

   Usage (needs Node + Playwright; not part of the daily refresh):
     python3 pipeline/build.py && node tools/make_og_images.js
   then rebuild so the images are copied into dist/. */
const http = require("http");
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const ROOT = path.resolve(__dirname, "..");
const DIST = path.join(ROOT, "dist");
const OUT = path.join(ROOT, "site", "assets", "og");

const CARDS = [
  { name: "home", page: "/", eyebrow: "Public data, made legible", accent: "#7CDFFF",
    title: ["What the numbers", "actually say."],
    sub: "Live dashboards built only from public data: government statistics, SEC filings and public announcements.",
    chips: ["The consumer", "AI at work", "Tech valuations", "Railroads", "Ships"] },
  { name: "macro", page: "/macro/", eyebrow: "Dashboard 01 · US macro", accent: "#FF815F",
    title: ["The consumer:", "state of the union"],
    sub: "Prices, wages, rates, jobs, credit and mood for the US household, from Fed, BLS, BEA and EIA data.",
    chips: ["Inflation", "Real wages", "Housing", "Credit", "Sentiment"] },
  { name: "ai", page: "/ai/", eyebrow: "Dashboard 02 · AI at work", accent: "#D9FF68",
    title: ["AI at work"],
    sub: "How many US businesses use AI, which industries lead, and what it is doing to jobs, from the Census Bureau's biweekly survey.",
    chips: ["Adoption", "By industry", "Jobs", "Census BTOS"] },
  { name: "tech", page: "/tech/", eyebrow: "Dashboard 03 · Tech valuations", accent: "#7CDFFF",
    title: ["Tech valuations", "& deals"],
    sub: "What public tech companies are worth against revenue and earnings, how sector multiples trend, and the deals that set prices.",
    chips: ["EV / revenue", "EV / EBITDA", "M&A comps", "Private rounds"] },
  { name: "ai-2027", page: "/ai-2027/", eyebrow: "Dashboard 04 · AI 2027 vs reality", accent: "#FF9BBE",
    title: ["AI 2027:", "script vs record"],
    sub: "Every dated prediction in the AI 2027 scenario, checked against what actually happened.",
    chips: ["36 predictions", "Ahead or behind", "With receipts"] },
  { name: "railroads", page: "/railroads/#1916.5", eyebrow: "Dashboard 05 · Railroads", accent: "#7CDFFF",
    title: ["200 years of", "railroads"],
    sub: "Every American railroad on one glowing map. Swipe through time, zoom into your town.",
    chips: ["Swipe: time", "Scroll: zoom", "Built vs. lost"] },
  { name: "ships", page: "/ships/#1855.99", eyebrow: "Dashboard 06 · Ship logbooks", accent: "#7CDFFF",
    title: ["The age of", "exploration,", "mapped"], size: 100,
    sub: "British, Dutch, Spanish and French ships, drawn day by day from their own logbooks.",
    chips: ["1750 to 1855", "By country", "Tap a ship"] },
];

function serve() {
  const types = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".json": "application/json" };
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      let p = path.join(DIST, decodeURIComponent(req.url.split("?")[0]));
      if (p.endsWith("/")) p = path.join(p, "index.html");
      if (!p.startsWith(DIST) || !fs.existsSync(p)) { res.writeHead(404); return res.end(); }
      res.writeHead(200, { "Content-Type": types[path.extname(p)] || "application/octet-stream" });
      fs.createReadStream(p).pipe(res);
    }).listen(0, () => resolve(server));
  });
}

const esc = (s) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

function cardHtml(c) {
  return `
  <div id="og" style="--k:${c.accent}">
    <div class="og-top">
      <span class="og-brand"><svg width="30" height="30" viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="square"><path d="M5 11 V5 H11"/><path d="M21 5 H27 V11"/><path d="M27 21 V27 H21"/><path d="M11 27 H5 V21"/><path d="M18 7.5 L11.5 16.5 H15 L14 24 L21.5 14.5 H17.5 Z" fill="#74E3FF" stroke="none"/></svg>Public Data</span>
      <span class="og-eyebrow"><i></i>${esc(c.eyebrow)}</span>
    </div>
    <h1${c.size ? ` style="font-size:${c.size}px"` : ""}>${c.title.map(esc).join("<br>")}</h1>
    <p>${esc(c.sub)}</p>
    <div class="og-foot">
      <span class="og-chips">${c.chips.map((x) => `<b>${esc(x)}</b>`).join("")}</span>
      <span class="og-url">public-data-agg.pages.dev</span>
    </div>
  </div>`;
}

const CSS = `
  .hud, #hint, #tip, #scrim, #labels { display: none !important; }
  main, footer, .topbar, .yolo-ticker, .yolo-hud { display: none !important; }
  #og { position: fixed; inset: 0; z-index: 10; padding: 52px 64px 50px; display: flex; flex-direction: column;
        color: #FCFCFE; font-family: Manrope, sans-serif;
        background: linear-gradient(90deg, rgba(4,5,7,.82) 0%, rgba(4,5,7,.55) 55%, rgba(4,5,7,.08) 100%); }
  .og-top { display: flex; align-items: center; justify-content: space-between; }
  .og-brand { display: inline-flex; align-items: center; gap: 14px; font-weight: 800; font-size: 30px; letter-spacing: -.03em; }
  .og-eyebrow { display: inline-flex; align-items: center; gap: 12px; font: 500 18px/1 "IBM Plex Mono", monospace;
        letter-spacing: .16em; text-transform: uppercase; color: var(--k); }
  .og-eyebrow i { width: 10px; height: 10px; border-radius: 50%; background: var(--k); box-shadow: 0 0 16px 3px var(--k); }
  #og h1 { margin: auto 0 0; font: 400 124px/.9 Anton, Impact, sans-serif; text-transform: uppercase; letter-spacing: .005em;
        max-width: 1000px; background: linear-gradient(100deg, #FCFCFE 0%, #FCFCFE 18%, #7CDFFF 40%, #B79CFF 60%, #FF9BBE 82%);
        -webkit-background-clip: text; background-clip: text; color: transparent; }
  #og p { margin: 26px 0 0; max-width: 820px; font-size: 28px; line-height: 1.38; font-weight: 500; color: #C9CCD6; }
  .og-foot { display: flex; align-items: center; justify-content: space-between; gap: 20px; margin-top: 34px; }
  .og-chips { display: flex; gap: 10px; flex-wrap: nowrap; }
  .og-chips b { font: 500 17px/1 "IBM Plex Mono", monospace; letter-spacing: .02em; padding: 10px 16px; border-radius: 999px;
        border: 1px solid rgba(255,255,255,.26); background: rgba(4,5,7,.45); color: #E4E6EE; white-space: nowrap; }
  .og-url { font: 500 18px/1 "IBM Plex Mono", monospace; color: #8F94A3; white-space: nowrap; }
`;

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const server = await serve();
  const base = `http://localhost:${server.address().port}`;
  const browser = await chromium.launch({ args: ["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"] });
  const ctx = await browser.newContext({ viewport: { width: 1200, height: 630 }, deviceScaleFactor: 2 });
  await ctx.addInitScript(() => { try { localStorage.setItem("yolo", "1"); } catch (e) { /* ignore */ } });
  const only = process.argv.slice(2); // e.g. "node tools/make_og_images.js railroads" redraws one card
  for (const c of CARDS.filter((x) => !only.length || only.includes(x.name))) {
    const page = await ctx.newPage();
    await page.goto(base + c.page, { waitUntil: "networkidle" });
    if (["railroads", "ships"].includes(c.name)) await page.addStyleTag({ url: "https://fonts.googleapis.com/css2?family=Anton&family=Manrope:wght@400;500;800&display=swap" }); // this page skips yolo.js
    await page.addStyleTag({ content: CSS });
    await page.evaluate((h) => document.body.insertAdjacentHTML("beforeend", h), cardHtml(c));
    await page.evaluate(() => document.fonts.ready);
    // sweep a pointer through the right side so the threads gather and glow there, away from the text
    for (let i = 0; i <= 24; i++) { await page.mouse.move(820 + i * 12, 150 + i * 13); await page.waitForTimeout(40); }
    await page.waitForTimeout(500);
    const file = path.join(OUT, `${c.name}.jpg`);
    await page.screenshot({ path: file, type: "jpeg", quality: 86 });
    console.log(`wrote ${path.relative(ROOT, file)} (${Math.round(fs.statSync(file).size / 1024)} KB)`);
    await page.close();
  }
  await browser.close();
  server.close();
})();
