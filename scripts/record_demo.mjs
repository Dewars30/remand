import { execFileSync } from "node:child_process";
import fs from "node:fs";
import { createRequire } from "node:module";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(new URL("../web/package.json", import.meta.url));
const { chromium } = require("playwright-core");

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ROOT_DIR = path.resolve(__dirname, "..");

const APP_URL = process.env.REMAND_DEMO_URL ?? "http://127.0.0.1:4173/";
const OUTPUT_PATH = path.resolve(
  ROOT_DIR,
  process.env.REMAND_DEMO_OUT ?? "output/remand-launch-16x9.mp4",
);
const VIEWPORT = { width: 1920, height: 1080 };

function resolveChromiumPath() {
  if (
    process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH &&
    fs.existsSync(process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH)
  ) {
    return process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH;
  }

  const preferred = path.join(
    os.homedir(),
    "Library/Caches/ms-playwright/chromium-1255/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
  );
  if (fs.existsSync(preferred)) {
    return preferred;
  }

  const cacheRoot = path.join(os.homedir(), "Library/Caches/ms-playwright");
  if (fs.existsSync(cacheRoot)) {
    for (const entry of fs.readdirSync(cacheRoot).sort().reverse()) {
      if (!entry.startsWith("chromium-")) continue;
      for (const archDir of ["chrome-mac-arm64", "chrome-mac-x64", "chrome-mac"]) {
        const candidate = path.join(
          cacheRoot,
          entry,
          archDir,
          "Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
        );
        if (fs.existsSync(candidate)) {
          return candidate;
        }
      }
    }
  }

  throw new Error(
    "Unable to locate cached Chromium binary. Set PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH.",
  );
}

async function injectReticle(page) {
  await page.addInitScript(() => {
    const install = () => {
      if (document.getElementById("remand-demo-cursor")) return;
      const el = document.createElement("div");
      el.id = "remand-demo-cursor";
      Object.assign(el.style, {
        position: "fixed",
        left: "0px",
        top: "0px",
        width: "22px",
        height: "22px",
        marginLeft: "-11px",
        marginTop: "-11px",
        borderRadius: "9999px",
        border: "1.5px solid rgba(17, 17, 16, 0.85)",
        background: "rgba(255, 255, 255, 0.35)",
        boxShadow: "0 0 0 1px rgba(255,255,255,0.75), 0 4px 12px rgba(0,0,0,0.22)",
        pointerEvents: "none",
        zIndex: "2147483647",
        transform: "translate3d(-100px, -100px, 0) scale(1)",
        transition:
          "transform 260ms cubic-bezier(0.22, 1, 0.36, 1), background-color 140ms ease",
      });

      const dot = document.createElement("div");
      Object.assign(dot.style, {
        position: "absolute",
        left: "50%",
        top: "50%",
        width: "5px",
        height: "5px",
        marginLeft: "-2.5px",
        marginTop: "-2.5px",
        borderRadius: "9999px",
        background: "#ea580c",
      });
      el.appendChild(dot);

      window.__remandCursor = { x: -100, y: -100, scale: 1 };
      window.__moveDemoCursor = (x, y, pulse = false) => {
        window.__remandCursor.x = x;
        window.__remandCursor.y = y;
        const scale = pulse ? 0.78 : 1;
        el.style.transform = `translate3d(${x}px, ${y}px, 0) scale(${scale})`;
        if (pulse) {
          el.style.background = "rgba(234, 88, 12, 0.25)";
          setTimeout(() => {
            el.style.transform = `translate3d(${x}px, ${y}px, 0) scale(1)`;
            el.style.background = "rgba(255, 255, 255, 0.35)";
          }, 160);
        }
      };

      (document.body || document.documentElement).appendChild(el);
    };

    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", install, { once: true });
    } else {
      install();
    }
  });
}

async function smoothMove(page, x, y, steps = 10) {
  await page.mouse.move(x, y, { steps });
  await page.evaluate(
    ([cx, cy]) => window.__moveDemoCursor?.(cx, cy, false),
    [x, y],
  );
}

async function smoothScrollTo(page, selector) {
  const loc = page.locator(selector).first();
  await loc.waitFor({ state: "visible", timeout: 10000 });
  const targetY = await loc.evaluate((el) => {
    const rect = el.getBoundingClientRect();
    return Math.max(0, window.scrollY + rect.top - 110);
  });
  await page.evaluate(async (destY) => {
    const startY = window.scrollY;
    const distance = destY - startY;
    const duration = Math.min(750, Math.max(320, Math.abs(distance) * 0.45));
    const start = performance.now();
    await new Promise((resolve) => {
      function tick(now) {
        const t = Math.min(1, (now - start) / duration);
        const eased = 1 - Math.pow(1 - t, 3);
        window.scrollTo({ top: startY + distance * eased, behavior: "instant" });
        if (t < 1) requestAnimationFrame(tick);
        else resolve();
      }
      requestAnimationFrame(tick);
    });
  }, targetY);
  await page.waitForTimeout(200);
}

async function smoothClick(page, selector, waitBefore = 250) {
  const loc = page.locator(selector).first();
  await loc.waitFor({ state: "visible", timeout: 10000 });
  const box = await loc.boundingBox();
  if (!box) {
    throw new Error(`No bounding box for selector: ${selector}`);
  }
  const cx = box.x + box.width / 2;
  const cy = box.y + box.height / 2;
  if (cy < 72 || cy > VIEWPORT.height - 40) {
    await smoothScrollTo(page, selector);
  }
  const updated = await loc.boundingBox();
  const tx = updated.x + updated.width / 2;
  const ty = updated.y + updated.height / 2;
  await smoothMove(page, tx, ty, 12);
  await page.waitForTimeout(waitBefore);
  await page.evaluate(
    ([px, py]) => window.__moveDemoCursor?.(px, py, true),
    [tx, ty],
  );
  await page.mouse.click(tx, ty);
  await page.waitForTimeout(180);
}

async function main() {
  const executablePath = resolveChromiumPath();
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "remand-demo-"));
  let browser;
  let context;
  let page;

  try {
    console.log(`[record_demo] Chromium: ${executablePath}`);
    console.log(`[record_demo] Target URL: ${APP_URL}`);

    browser = await chromium.launch({
      executablePath,
      headless: true,
      args: [
        "--disable-dev-shm-usage",
        "--font-render-hinting=none",
        "--disable-background-timer-throttling",
      ],
    });

    context = await browser.newContext({
      viewport: VIEWPORT,
      deviceScaleFactor: 1,
      recordVideo: {
        dir: tmpDir,
        size: VIEWPORT,
      },
    });

    page = await context.newPage();
    await injectReticle(page);

    // Beat 1: Mission 01 Pre-Flight Gate (~5.2s)
    await page.goto(APP_URL, { waitUntil: "networkidle" });
    await page.evaluate(() => document.fonts.ready);
    await smoothMove(page, 960, 420, 6);
    await page.waitForTimeout(3600);
    await smoothClick(page, 'button:has-text("Approve & Ship")', 350);

    // Beat 2: Optical Field + BM25 RAG Contrast + Evidence Triptych (~13.0s)
    await page.waitForTimeout(2200);
    const canvas = page.locator("canvas").first();
    await canvas.waitFor({ state: "visible", timeout: 10000 });
    const cbox = await canvas.boundingBox();
    if (cbox) {
      const yMid = cbox.y + cbox.height * 0.48;
      for (const frac of [0.15, 0.38, 0.65, 0.88]) {
        await smoothMove(page, cbox.x + cbox.width * frac, yMid, 10);
        await page.waitForTimeout(280);
      }
    }
    await smoothClick(page, 'button:has-text("BM25 RAG (0/2)")', 280);
    await page.waitForTimeout(2600);
    await smoothClick(page, 'button:has-text("SubQ SSA (2/2)")', 280);
    await page.waitForTimeout(1600);
    await smoothScrollTo(page, 'h3:has-text("Exact divergence at Turn 158")');
    await page.waitForTimeout(2400);

    // Beat 3: Live Deterministic Docker Replay (~7.5s)
    await smoothScrollTo(
      page,
      'h2:has-text("Live execution proof, not just an opinion.")',
    );
    await page.waitForTimeout(700);
    await smoothClick(page, 'button:has-text("Stream verification (R)")', 300);
    await page.waitForTimeout(4400);

    // Beat 4: Mission 02 Matched Precedence Flip (+467 tokens) (~11.0s)
    await smoothClick(
      page,
      'button:has-text("Advance to Mission 02: Precedence Flip")',
      300,
    );
    await page.evaluate(() =>
      window.scrollTo({ top: 0, behavior: "instant" }),
    );
    await page.waitForTimeout(2300);
    await smoothClick(page, 'button:has-text("Hold for Review")', 320);
    await page.waitForTimeout(2500);
    await smoothScrollTo(
      page,
      'h2:has-text("Live execution proof, not just an opinion.")',
    );
    await page.waitForTimeout(500);
    await smoothClick(page, 'button:has-text("Stream verification (R)")', 280);
    await page.waitForTimeout(3200);

    // Beat 5: Eval Ledger Benchmark Table (~5.5s)
    await smoothClick(page, 'header button:has-text("Eval Ledger")', 300);
    await page.evaluate(() =>
      window.scrollTo({ top: 0, behavior: "instant" }),
    );
    await page.waitForTimeout(4800);

    const video = page.video();
    await context.close();
    context = null;
    await browser.close();
    browser = null;

    const webmPath = await video.path();
    fs.mkdirSync(path.dirname(OUTPUT_PATH), { recursive: true });

    console.log(`[record_demo] Transcoding ${webmPath} -> ${OUTPUT_PATH}`);
    execFileSync(
      "ffmpeg",
      [
        "-y",
        "-i",
        webmPath,
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        "18",
        "-preset",
        "medium",
        "-movflags",
        "+faststart",
        "-an",
        OUTPUT_PATH,
      ],
      { stdio: "inherit" },
    );

    console.log(`[record_demo] Wrote ${OUTPUT_PATH}`);
  } finally {
    if (context) await context.close().catch(() => {});
    if (browser) await browser.close().catch(() => {});
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

main().catch((err) => {
  console.error("[record_demo] Fatal error:", err);
  process.exit(1);
});
