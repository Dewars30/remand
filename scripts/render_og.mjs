// Render the share images from the real components: the score card (variant "og") for
// every possible score and the spoiler-free landing card, each 1200x630.
// Vercel's build machines have no Chromium, so the PNGs are rendered here and committed;
// the Vite build copies them into dist/og/ and writes the matching s/<n>.html pages.
// Usage: node scripts/render_og.mjs --serve   (builds nothing; serves web/dist itself)
//        node scripts/render_og.mjs [url]     (against a server you started)
import { spawn } from "node:child_process";
import crypto from "node:crypto";
import fs from "node:fs";
import { createRequire } from "node:module";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(new URL("../web/package.json", import.meta.url));
const { chromium } = require("playwright-core");

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const args = process.argv.slice(2);
const serve = args.includes("--serve");
const url = args.find(a => !a.startsWith("--")) ?? (serve ? "http://127.0.0.1:4174/" : "http://127.0.0.1:4173/");
const outDir = path.join(ROOT, "web/share/og");
fs.mkdirSync(outDir, { recursive: true });

const game = JSON.parse(fs.readFileSync(path.join(ROOT, "web/public/traces/game.json"), "utf8"));
const total = game.rounds.filter(r => r.scored).length;
const hard = JSON.parse(fs.readFileSync(path.join(ROOT, "web/public/traces/hard.json"), "utf8"));
const hardTotal = hard.cards.length;

function chromiumPath() {
  const root = path.join(os.homedir(), "Library/Caches/ms-playwright");
  for (const entry of fs.readdirSync(root).sort().reverse()) {
    if (!entry.startsWith("chromium-")) continue;
    const exe = path.join(root, entry, "chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing");
    if (fs.existsSync(exe)) return exe;
  }
  throw new Error("No cached Playwright Chromium found");
}

const targets = [
  ["landing", "#/og/landing"],
  ...Array.from({ length: total + 1 }, (_, n) => [`score-${n}`, `#/og/score/${n}`]),
  ...Array.from({ length: hardTotal + 1 }, (_, n) => [`hard-score-${n}`, `#/og/hard/${n}`]),
];
let server = null;
if (serve) {
  server = spawn("npx", ["vite", "preview", "--host", "127.0.0.1", "--port", "4174", "--strictPort"], { cwd: path.join(ROOT, "web"), stdio: "ignore" });
  for (let i = 0; ; i++) {
    try {
      if ((await fetch(url)).ok) break;
    } catch {
      /* not up yet */
    }
    if (i > 50) {
      server.kill();
      throw new Error("vite preview did not start");
    }
    await new Promise(r => setTimeout(r, 200));
  }
}
const browser = await chromium.launch({ executablePath: chromiumPath() });
const images = {};
try {
  const page = await browser.newPage({ viewport: { width: 1200, height: 630 }, deviceScaleFactor: 1 });
  for (const [name, hash] of targets) {
    await page.goto(new URL(`/${hash}`, url).toString(), { waitUntil: "networkidle" });
    const card = page.locator("#og > div");
    await card.waitFor();
    await page.evaluate(() => document.fonts.ready);
    const box = await card.boundingBox();
    if (!box || Math.round(box.width) !== 1200 || Math.round(box.height) !== 630) throw new Error(`${name}: card is ${box?.width}x${box?.height}, want 1200x630`);
    const file = path.join(outDir, `${name}.png`);
    await card.screenshot({ path: file });
    images[name] = crypto.createHash("sha256").update(fs.readFileSync(file)).digest("hex");
    console.log(`web/share/og/${name}.png`);
  }
} finally {
  await browser.close();
  server?.kill();
}
// The scores the images were drawn from; scripts/check_share_pages.py fails if game.json moves on.
const manifest = { scores: game.scores, hard_scores: hard.scores, rounds: game.rounds.map(r => [r.case_id, r.remand, r.grep_agent, r.ground_truth]), images };
fs.writeFileSync(path.join(outDir, "manifest.json"), `${JSON.stringify(manifest, null, 2)}\n`);
