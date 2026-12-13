// Record a Playwright video of one featured recorded run playing at 10x.
// Usage: node scripts/record_trace_playback.mjs [caseTitle] [url]
// Writes data/private/codex_motion/playback-10x.webm (gitignored).
import fs from "node:fs";
import { createRequire } from "node:module";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(new URL("../web/package.json", import.meta.url));
const { chromium } = require("playwright-core");

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const caseTitle = process.argv[2] ?? "C right, B1 wrong";
const url = process.argv[3] ?? "http://127.0.0.1:5173/";
const outDir = path.join(ROOT, "data/private/codex_motion");
const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "remand-video-"));
fs.mkdirSync(outDir, { recursive: true });

const root = path.join(os.homedir(), "Library/Caches/ms-playwright");
const exe = fs
  .readdirSync(root)
  .filter(e => e.startsWith("chromium-"))
  .sort()
  .reverse()
  .map(e => path.join(root, e, "chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing"))
  .find(p => fs.existsSync(p));

const browser = await chromium.launch({ executablePath: exe });
const size = { width: 1440, height: 900 };
const context = await browser.newContext({ viewport: size, recordVideo: { dir: tmpDir, size } });
const page = await context.newPage();
await page.goto(url, { waitUntil: "networkidle" });
await page.getByRole("button", { name: "Recorded runs" }).first().click();
await page.getByRole("tab", { name: new RegExp(caseTitle) }).click();
await page.waitForTimeout(800);
await page.evaluate(() => {
  const el = document.querySelector('[data-testid="playback-label"]');
  const top = (el?.getBoundingClientRect().top ?? 0) + window.scrollY - 96;
  window.scrollTo({ top, behavior: "instant" });
});
await page.getByRole("radio", { name: "10x" }).click();
await page.getByRole("button", { name: "Play recorded playback" }).click();
const started = Date.now();
await page.waitForFunction(
  () => /paused/.test(document.querySelector('[data-testid="playback-label"]')?.textContent ?? ""),
  null,
  { timeout: 60_000, polling: 250 },
);
const playedMs = Date.now() - started;
await page.waitForTimeout(1500);
const video = page.video();
await context.close();
await browser.close();
const out = path.join(outDir, "playback-10x.webm");
fs.copyFileSync(await video.path(), out);
console.log(`${out} · playback ran ${(playedMs / 1000).toFixed(1)} s`);
