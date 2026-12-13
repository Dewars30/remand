// Screenshot the site at 1440 and 390 for before/after comparisons.
// Usage: node scripts/site_shots.mjs <label> [url]
// Writes data/private/codex_motion/<label>-<view>-<width>.png (gitignored).
import fs from "node:fs";
import { createRequire } from "node:module";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(new URL("../web/package.json", import.meta.url));
const { chromium } = require("playwright-core");

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const label = process.argv[2] ?? "shot";
const url = process.argv[3] ?? "http://127.0.0.1:5173/";
const outDir = path.join(ROOT, "data/private/codex_motion");
fs.mkdirSync(outDir, { recursive: true });

function chromiumPath() {
  const root = path.join(os.homedir(), "Library/Caches/ms-playwright");
  for (const entry of fs.readdirSync(root).sort().reverse()) {
    if (!entry.startsWith("chromium-")) continue;
    const exe = path.join(
      root,
      entry,
      "chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
    );
    if (fs.existsSync(exe)) return exe;
  }
  throw new Error("No cached Playwright Chromium found");
}

const browser = await chromium.launch({ executablePath: chromiumPath() });
const errors = [];
for (const width of [1440, 390]) {
  for (const reduced of [false, true]) {
    if (reduced && width !== 1440) continue;
    const context = await browser.newContext({
      viewport: { width, height: width === 390 ? 844 : 900 },
      deviceScaleFactor: 1,
      reducedMotion: reduced ? "reduce" : "no-preference",
    });
    const page = await context.newPage();
    page.on("console", msg => msg.type() === "error" && errors.push(`${width}: ${msg.text()}`));
    page.on("pageerror", err => errors.push(`${width}: ${err.message}`));
    const tag = reduced ? `${width}-reduced` : `${width}`;
    await page.goto(url, { waitUntil: "networkidle" });
    await page.waitForTimeout(1500);
    await page.screenshot({ path: path.join(outDir, `${label}-preflight-${tag}.png`), fullPage: true });
    await page.keyboard.press("h");
    await page.waitForTimeout(2500);
    await page.screenshot({ path: path.join(outDir, `${label}-ruled-${tag}.png`), fullPage: true });
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    if (overflow > 0) errors.push(`${tag}: horizontal overflow ${overflow}px`);
    await page.keyboard.press(String(await page.evaluate(() => document.querySelectorAll('nav[aria-label="Primary views"] button').length || 2)));
    await page.waitForTimeout(1500);
    await page.screenshot({ path: path.join(outDir, `${label}-eval-${tag}.png`), fullPage: true });
    await context.close();
  }
}
await browser.close();
console.log(errors.length ? errors.join("\n") : "no console errors, no overflow");
