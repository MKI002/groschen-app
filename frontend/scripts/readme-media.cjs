// Makes the pictures and clips the README shows (docs/readme), from the web demo's made-up data.
//   cd frontend && npm ci && npm run build:demo && node scripts/readme-media.cjs
// Add --stills to leave the two clips as they are, or --clips to make only those. Needs
// Playwright with Chromium, and for the clips ffmpeg and img2webp (the "webp" package).
// The layouts for the banner, the phone line-up and the network picture are the HTML files in
// docs/readme/src.
const { chromium } = require("playwright");
const { execFileSync } = require("child_process");
const fs = require("fs");
const os = require("os");
const path = require("path");

const FRONT = path.resolve(__dirname, "..");
const DEMO = path.join(FRONT, "dist-demo");
const SRC = path.resolve(FRONT, "../docs/readme/src");
const OUT = path.resolve(FRONT, "../docs/readme");
const WORK = fs.mkdtempSync(path.join(os.tmpdir(), "groschen-readme-"));
const RAW = path.join(WORK, "raw");
const CLIP_WIDTH = 1600; // the clips are shown about 850 wide, so this stays sharp on a dense screen
const PAD = 22; // room around a card, in CSS pixels; 836 + 2 * 22 = an 880 wide panel

// The built demo is handed to the browser straight from disk under a made-up address, so no
// server has to run. It expects to live under /groschen-app/, like on GitHub Pages.
const BASE = "https://groschen.invalid/groschen-app/";
function fromDisk(route) {
  const rel = decodeURIComponent(new URL(route.request().url()).pathname).replace(/^\/groschen-app/, "");
  let file = path.join(DEMO, rel);
  if (!file.startsWith(DEMO + path.sep) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) file = path.join(DEMO, "index.html");
  return route.fulfill({ path: file });
}

// The demo's own "this is a demo" pill would sit on top of every picture.
const NO_PILL = 'a[href="https://github.com/MKI002/groschen-app"][style*="position:fixed"]{display:none!important}';
// A drawn pointer, since a headless browser has none: a ring that shrinks while pressed.
const POINTER = () => {
  const make = () => {
    const c = document.createElement("div");
    c.style.cssText = "position:fixed;left:0;top:0;width:22px;height:22px;margin:-11px 0 0 -11px;border-radius:50%;background:rgba(236,237,239,.22);border:1.5px solid rgba(236,237,239,.85);z-index:99999;pointer-events:none;transform:translate(-50px,-50px);transition:width .12s,height .12s,margin .12s,background .12s";
    document.body.appendChild(c);
    addEventListener("mousemove", (e) => { c.style.transform = `translate(${e.clientX}px,${e.clientY}px)`; }, true);
    addEventListener("mousedown", () => { c.style.width = c.style.height = "15px"; c.style.margin = "-7.5px 0 0 -7.5px"; c.style.background = "rgba(232,203,138,.6)"; }, true);
    addEventListener("mouseup", () => { c.style.width = c.style.height = "22px"; c.style.margin = "-11px 0 0 -11px"; c.style.background = "rgba(236,237,239,.22)"; }, true);
  };
  if (document.body) make(); else document.addEventListener("DOMContentLoaded", make);
};

async function open(browser, { width, height, scale = 2, mobile = false, pointer = false }) {
  const ctx = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: scale, locale: "en-GB", isMobile: mobile, hasTouch: mobile });
  await ctx.addInitScript((css) => {
    try { localStorage.setItem("groschen.lang", "en"); } catch { /* storage blocked */ }
    const add = () => { const s = document.createElement("style"); s.textContent = css; document.head.appendChild(s); };
    if (document.head) add(); else document.addEventListener("DOMContentLoaded", add);
  }, NO_PILL);
  if (pointer) {
    await ctx.addInitScript(POINTER);
    // In a clip, the slowly drifting glow behind the page would change every pixel of every
    // frame, which costs size and sharpness. It stands still while recording.
    await ctx.addInitScript((css) => {
      const add = () => { const s = document.createElement("style"); s.textContent = css; document.head.appendChild(s); };
      if (document.head) add(); else document.addEventListener("DOMContentLoaded", add);
    }, ".mesh,.mesh i{animation:none!important}");
  }
  await ctx.route(BASE.replace("/groschen-app/", "/**"), fromDisk);
  const page = await ctx.newPage();
  const go = async (route, wait = 4500) => { await page.goto(BASE + route); await page.waitForTimeout(wait); };
  return { ctx, page, go };
}

// One or more cards with a little of the page around them. `hide` takes neighbours out of the
// picture that would otherwise peek in at an edge.
async function clip(page, name, selectors, { maxHeight, hide } = {}) {
  if (hide) await page.addStyleTag({ content: `${hide}{visibility:hidden!important}` });
  const box = await page.evaluate((sels) => {
    let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    for (const s of sels) {
      const el = document.querySelector(s);
      if (!el) throw new Error("nothing matches " + s);
      const b = el.getBoundingClientRect();
      x0 = Math.min(x0, b.left); y0 = Math.min(y0, b.top + scrollY); x1 = Math.max(x1, b.right); y1 = Math.max(y1, b.bottom + scrollY);
    }
    return { x0, y0, x1, y1 };
  }, selectors);
  const height = Math.min(box.y1 - box.y0 + 2 * PAD, maxHeight || 1e9);
  await page.screenshot({ path: path.join(RAW, name + ".png"), fullPage: true, clip: { x: Math.round(box.x0 - PAD), y: Math.round(box.y0 - PAD), width: Math.round(box.x1 - box.x0 + 2 * PAD), height: Math.round(height) } });
}

async function stills(browser) {
  let s = await open(browser, { width: 1160, height: 1700 });
  await s.go("", 5000);
  await clip(s.page, "payday", [".ov-top"], { hide: ".ph" });
  await clip(s.page, "flow", [".flowcard"]);
  await s.go("transactions"); await clip(s.page, "transactions", [".txcard"], { maxHeight: 640 });
  await s.go("spending"); await clip(s.page, "year", [".page > .card:not(.spendcard)"]);
  await s.go("recurring"); await clip(s.page, "changes", [".card.changes"]);
  await s.go("recurring?view=orbit", 6000); await clip(s.page, "orbit", [".orbit-card"]);
  await s.go("recurring?view=calendar"); await clip(s.page, "calendar", [".calcard"]);
  await s.go("investments", 5500); await clip(s.page, "depot", [".invhero"], { hide: ".invhero ~ *" });
  await s.go("investments/forecast", 5500); await clip(s.page, "forecast", [".card.fc"]);
  await s.go("networth", 5500); await clip(s.page, "plans", [".card.plans"]);
  await s.ctx.close();
  s = await open(browser, { width: 1440, height: 900 });
  await s.go("", 5500); await s.page.screenshot({ path: path.join(RAW, "window-overview.png") });
  await s.ctx.close();
  s = await open(browser, { width: 390, height: 844, scale: 3, mobile: true });
  for (const route of ["", "transactions", "investments"]) { await s.go(route); await s.page.screenshot({ path: path.join(RAW, `phone-${route || "overview"}.png`) }); }
  await s.ctx.close();
}

// Records what the page paints while `act` drives it, at twice the size it is shown, and packs
// the frames into an animated WebP: full colour, unlike a GIF with its 256.
async function clipOf(browser, name, view, act, { speed = 1, quality = 88 } = {}) {
  const s = await open(browser, { ...view, scale: 2, pointer: true });
  const dir = path.join(WORK, name); fs.mkdirSync(dir);
  const cdp = await s.ctx.newCDPSession(s.page);
  const frames = []; let recording = false;
  cdp.on("Page.screencastFrame", (f) => {
    cdp.send("Page.screencastFrameAck", { sessionId: f.sessionId }).catch(() => {});
    if (!recording) return;
    const file = path.join(dir, String(frames.length).padStart(5, "0") + ".png");
    fs.writeFileSync(file, Buffer.from(f.data, "base64"));
    frames.push({ file, at: f.metadata.timestamp });
  });
  const page = s.page; let mx = view.width / 2, my = view.height / 2;
  const ease = (k) => (k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2);
  const tools = {
    page, go: s.go,
    start: async () => { await cdp.send("Page.startScreencast", { format: "png", everyNthFrame: 1 }); recording = true; },
    wait: (ms) => page.waitForTimeout(ms),
    glide: async (x, y, ms = 420) => {
      const steps = Math.max(6, Math.round(ms / 30));
      for (let i = 1; i <= steps; i++) { await page.mouse.move(mx + (x - mx) * ease(i / steps), my + (y - my) * ease(i / steps)); await page.waitForTimeout(14); }
      mx = x; my = y;
    },
    click: async (locator, after) => {
      const b = await locator.boundingBox();
      await tools.glide(b.x + b.width / 2, b.y + b.height / 2);
      await page.waitForTimeout(120); await page.mouse.down(); await page.waitForTimeout(90); await page.mouse.up(); await page.waitForTimeout(after);
    },
    scrollTo: (y, ms) => page.evaluate(([y, ms]) => new Promise((done) => {
      const from = scrollY, t0 = performance.now();
      const step = (t) => { const k = Math.min(1, (t - t0) / ms), e = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2; scrollTo(0, from + (y - from) * e); if (k < 1) requestAnimationFrame(step); else done(); };
      requestAnimationFrame(step);
    }), [y, ms]),
  };
  await act(tools);
  recording = false;
  await cdp.send("Page.stopScreencast");
  await s.ctx.close();
  let list = "";
  frames.forEach((f, i) => { list += `file '${f.file}'\nduration ${(i + 1 < frames.length ? frames[i + 1].at - f.at : 0.8).toFixed(4)}\n`; });
  list += `file '${frames[frames.length - 1].file}'\n`;
  const listFile = path.join(dir, "frames.txt"); fs.writeFileSync(listFile, list);
  console.log(name, frames.length, "frames in", (frames[frames.length - 1].at - frames[0].at).toFixed(1), "s");
  // ffmpeg evens the frames out to 25 a second, img2webp packs them. A full picture every few
  // frames (-kmin, -kmax) is what keeps old pictures from ghosting through on the dark page.
  const seq = path.join(dir, "seq"); fs.mkdirSync(seq);
  execFileSync("ffmpeg", ["-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", listFile,
    "-vf", `setpts=PTS/${speed},fps=25,scale=${CLIP_WIDTH}:-2:flags=lanczos`, path.join(seq, "%05d.png")]);
  const pictures = fs.readdirSync(seq).sort().map((f) => path.join(seq, f));
  execFileSync("img2webp", ["-loop", "0", "-mixed", "-q", String(quality), "-m", "4", "-kmin", "3", "-kmax", "5", "-d", "40", ...pictures, "-o", path.join(OUT, name + ".webp")], { stdio: "ignore" });
}

async function clips(browser) {
  // A walk through the app: start-up, the flow of the money, transactions, the orbit, the depot, hidden amounts.
  await clipOf(browser, "tour", { width: 1280, height: 800 }, async (t) => {
    const nav = (name) => t.page.locator(".side-nav .nav", { hasText: new RegExp("^" + name) }).first();
    const eye = t.page.locator(".side-top .hide-btn");
    await t.go("investments", 2500); await t.go("recurring?view=orbit", 1500); // so nothing loads mid-clip
    await t.start();
    await t.page.goto(BASE); await t.page.mouse.move(640, 420);
    await t.wait(3500);
    await t.glide(760, 520, 300);
    await t.scrollTo(600, 1000); await t.wait(1900);
    await t.click(nav("Transactions"), 1300);
    await t.click(nav("Fixed costs"), 900);
    await t.click(t.page.locator(".ph-actions button", { hasText: "Orbit" }), 2100);
    await t.click(nav("Investments"), 2300);
    await t.click(eye, 1500);
    await t.click(eye, 1100);
  }, { speed: 1.3 });
  // The eye that hides every amount.
  await clipOf(browser, "hide", { width: 1000, height: 470 }, async (t) => {
    const eye = t.page.locator(".side-top .hide-btn");
    await t.go("", 5000);
    await t.page.mouse.move(520, 300);
    await t.start();
    await t.page.mouse.move(521, 300); await t.wait(700);
    await t.click(eye, 2200);
    await t.click(eye, 1300);
    await t.glide(520, 300, 600); await t.wait(300);
  });
}

// Lays the raw captures out with the files in docs/readme/src and saves the finished pictures.
async function compose(browser) {
  for (const f of fs.readdirSync(SRC)) fs.copyFileSync(path.join(SRC, f), path.join(WORK, f));
  fs.copyFileSync(path.join(FRONT, "node_modules/@fontsource-variable/figtree/files/figtree-latin-wght-normal.woff2"), path.join(WORK, "figtree.woff2"));
  fs.copyFileSync(path.join(FRONT, "public/favicon.svg"), path.join(WORK, "logo.svg"));
  const shoot = async (file, query, out, scale = 2) => {
    const ctx = await browser.newContext({ viewport: { width: 1400, height: 1000 }, deviceScaleFactor: scale });
    const page = await ctx.newPage();
    await page.goto("file://" + path.join(WORK, file) + query);
    await page.evaluate(() => Promise.all([document.fonts.ready, ...[...document.images].map((i) => i.decode().catch(() => {}))]));
    await page.waitForTimeout(300);
    await page.locator("#c").screenshot({ path: path.join(OUT, out + ".png"), omitBackground: true });
    await ctx.close();
  };
  await shoot("hero.html", "", "hero", 1.5);
  await shoot("phones.html", "", "phones");
  await shoot("network.html", "", "network");
  await shoot("social.html", "", "social-preview", 1);
  for (const name of ["payday", "flow", "year", "changes", "depot"]) await shoot("panel.html", `?src=${name}`, name);
  await shoot("panel.html", "?src=transactions&fade=1", "transactions");
  // Shown side by side, so each pair is padded to one height.
  for (const name of ["orbit", "calendar"]) await shoot("panel.html", `?src=${name}&h=759`, name);
  for (const name of ["forecast", "plans"]) await shoot("panel.html", `?src=${name}&h=721`, name);
}

(async () => {
  if (!fs.existsSync(path.join(DEMO, "index.html"))) throw new Error("Build the demo first: npm run build:demo");
  fs.mkdirSync(RAW, { recursive: true }); fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch();
  try {
    if (!process.argv.includes("--clips")) await stills(browser);
    if (!process.argv.includes("--stills")) await clips(browser);
    if (!process.argv.includes("--clips")) await compose(browser);
  } finally {
    await browser.close();
    if (process.argv.includes("--keep")) console.log("kept", WORK); else fs.rmSync(WORK, { recursive: true, force: true });
  }
  for (const f of fs.readdirSync(OUT).filter((f) => /\.(png|webp)$/.test(f)).sort()) console.log(f.padEnd(24), Math.round(fs.statSync(path.join(OUT, f)).size / 1024) + " KB");
})();
