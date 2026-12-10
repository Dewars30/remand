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

async function injectDemoChrome(page) {
  await page.addInitScript(() => {
    const install = () => {
      if (!document.getElementById("remand-demo-cursor")) {
        const cursor = document.createElement("div");
        cursor.id = "remand-demo-cursor";
        Object.assign(cursor.style, {
          position: "fixed",
          left: "0px",
          top: "0px",
          width: "22px",
          height: "22px",
          marginLeft: "-11px",
          marginTop: "-11px",
          borderRadius: "9999px",
          border: "1.5px solid rgba(17, 17, 16, 0.88)",
          background: "rgba(255, 255, 255, 0.42)",
          boxShadow: "0 0 0 1px rgba(255,255,255,0.8), 0 4px 12px rgba(0,0,0,0.22)",
          pointerEvents: "none",
          zIndex: "2147483647",
          transform: "translate3d(-100px, -100px, 0) scale(1)",
          transition:
            "transform 250ms cubic-bezier(0.22, 1, 0.36, 1), background-color 140ms ease",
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
          background: "#2450D6",
        });
        cursor.appendChild(dot);
        (document.body || document.documentElement).appendChild(cursor);

        window.__moveDemoCursor = (x, y, pulse = false) => {
          const scale = pulse ? 0.78 : 1;
          cursor.style.transform = `translate3d(${x}px, ${y}px, 0) scale(${scale})`;
          if (pulse) {
            cursor.style.background = "rgba(36, 80, 214, 0.28)";
            setTimeout(() => {
              cursor.style.transform = `translate3d(${x}px, ${y}px, 0) scale(1)`;
              cursor.style.background = "rgba(255, 255, 255, 0.42)";
            }, 160);
          }
        };
      }

      if (!document.getElementById("remand-yc-caption")) {
        const bar = document.createElement("div");
        bar.id = "remand-yc-caption";
        Object.assign(bar.style, {
          position: "fixed",
          left: "50%",
          bottom: "28px",
          transform: "translateX(-50%) translateY(8px)",
          opacity: "0",
          pointerEvents: "none",
          zIndex: "2147483646",
          display: "flex",
          alignItems: "center",
          gap: "16px",
          maxWidth: "1600px",
          background: "rgba(9, 9, 11, 0.94)",
          color: "#FAFAFA",
          border: "1px solid rgba(255, 255, 255, 0.22)",
          borderLeft: "5px solid #2450D6",
          borderRadius: "2px",
          padding: "12px 20px",
          boxShadow: "0 18px 46px rgba(0, 0, 0, 0.42)",
          backdropFilter: "blur(8px)",
          transition: "opacity 220ms ease, transform 220ms ease, border-left-color 220ms ease",
          fontFamily: '"Manrope", system-ui, sans-serif',
        });

        // Keep corner toast notifications from colliding with bottom lower-third film captions
        const styleTag = document.createElement("style");
        styleTag.textContent = "[data-sonner-toaster] { display: none !important; }";
        (document.head || document.documentElement).appendChild(styleTag);

        const tag = document.createElement("span");
        tag.id = "remand-yc-tag";
        Object.assign(tag.style, {
          fontFamily: '"Roboto Mono", monospace',
          fontSize: "12.5px",
          fontWeight: "600",
          letterSpacing: "0.04em",
          textTransform: "uppercase",
          color: "#F5C518",
          whiteSpace: "nowrap",
        });

        const headline = document.createElement("span");
        headline.id = "remand-yc-headline";
        Object.assign(headline.style, {
          fontSize: "16.5px",
          fontWeight: "600",
          letterSpacing: "-0.01em",
          color: "#FFFFFF",
          whiteSpace: "nowrap",
        });

        const stat = document.createElement("span");
        stat.id = "remand-yc-stat";
        Object.assign(stat.style, {
          fontFamily: '"Roboto Mono", monospace',
          fontSize: "13px",
          color: "rgba(250, 250, 250, 0.78)",
          borderLeft: "1px solid rgba(255, 255, 255, 0.2)",
          paddingLeft: "14px",
          whiteSpace: "nowrap",
        });

        bar.appendChild(tag);
        bar.appendChild(headline);
        bar.appendChild(stat);
        (document.body || document.documentElement).appendChild(bar);

        window.__setCaption = (accentHex, tagText, headlineText, statText) => {
          bar.style.borderLeftColor = accentHex;
          tag.style.color = accentHex;
          tag.textContent = tagText;
          headline.textContent = headlineText;
          stat.textContent = statText;
          bar.style.opacity = "1";
          bar.style.transform = "translateX(-50%) translateY(0px)";
        };
      }
    };

    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", install, { once: true });
    } else {
      install();
    }
  });
}

async function setCaption(page, accentHex, tagText, headlineText, statText) {
  await page.evaluate(
    ([a, t, h, s]) => window.__setCaption?.(a, t, h, s),
    [accentHex, tagText, headlineText, statText],
  );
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
    return Math.max(0, window.scrollY + rect.top - 108);
  });
  await page.evaluate(async (destY) => {
    const startY = window.scrollY;
    const distance = destY - startY;
    const duration = Math.min(720, Math.max(300, Math.abs(distance) * 0.42));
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
  await page.waitForTimeout(180);
}

async function smoothClick(page, selector, waitBefore = 220) {
  const loc = page.locator(selector).first();
  await loc.waitFor({ state: "visible", timeout: 10000 });
  const box = await loc.boundingBox();
  if (!box) {
    throw new Error(`No bounding box for selector: ${selector}`);
  }
  const cy = box.y + box.height / 2;
  if (cy < 72 || cy > VIEWPORT.height - 96) {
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
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "remand-yc-"));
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
      permissions: ["clipboard-read", "clipboard-write"],
      recordVideo: {
        dir: tmpDir,
        size: VIEWPORT,
      },
    });

    page = await context.newPage();
    await injectDemoChrome(page);

    // Beat 1: Pre-Flight Hook (~5.2s)
    await page.goto(APP_URL, { waitUntil: "networkidle" });
    await page.evaluate(() => document.fonts.ready);
    await setCaption(
      page,
      "#E03E36",
      "BEAT 01 · THE TRAP",
      "12/12 local checks passed. Would you ship this PR?",
      "0.10% handoff vs 1,654,731 uncompacted tokens",
    );
    await smoothMove(page, 940, 390, 6);
    await page.waitForTimeout(3600);
    await smoothClick(page, 'button:has-text("Approve & Ship")', 320);

    // Beat 2: 1.65M Optical Field + BM25 RAG Echo Trap Contrast (~11.5s)
    await setCaption(
      page,
      "#2450D6",
      "BEAT 02 · SUBQ SSA",
      "Snap 1.3 pinpoints Turn 158 (85.7% mass); Savant 1.4 overturns SHIP → HOLD 97%",
      "1.43s ($0 output) -> 1 sparse pass",
    );
    await page.waitForTimeout(2300);
    const canvas = page.locator("canvas").first();
    await canvas.waitFor({ state: "visible", timeout: 10000 });
    const cbox = await canvas.boundingBox();
    if (cbox) {
      const yMid = cbox.y + cbox.height * 0.48;
      for (const frac of [0.14, 0.42, 0.72, 0.91]) {
        await smoothMove(page, cbox.x + cbox.width * frac, yMid, 9);
        await page.waitForTimeout(220);
      }
    }
    await setCaption(
      page,
      "#F5C518",
      "BM25 RAG FAILURE",
      "Top-12 BM25 RAG suffers a lexical echo trap: 0 L1/L2 governance chunks retrieved",
      "BM25 RAG: ABSTAIN (0 / 3)",
    );
    await smoothClick(page, 'button:has-text("BM25 RAG (0/3)")', 250);
    await page.waitForTimeout(2600);
    await smoothClick(page, 'button:has-text("SubQ SSA (3/3)")', 220);
    await page.waitForTimeout(900);

    // Beat 3: Warm KV-Prefix Cache Cross-Examination + Live Docker Replay (~13.5s)
    await smoothScrollTo(page, 'h3:has-text("Cross-examine the 1.65M-token record.")');
    await setCaption(
      page,
      "#2450D6",
      "BEAT 03 · KV PREFIX CACHE",
      "Interactive 1.65M-token cross-examination reuses 99.993% of KV cache",
      "32.3s · $0.0176 (10x cheaper than cold)",
    );
    await smoothClick(page, 'button:has-text("Governing Contract")', 260);
    await page.waitForTimeout(3000);

    await smoothScrollTo(
      page,
      'h2:has-text("Live execution proof, not just an opinion.")',
    );
    await setCaption(
      page,
      "#E03E36",
      "SEALED DOCKER REPLAY",
      "Restored PR #5552 contract fails the agent patch inside --network=none Docker",
      "Agent PASS (exit 0) -> Upstream FAIL (exit 1)",
    );
    await smoothClick(page, 'button:has-text("Stream verification (R)")', 280);
    await page.waitForTimeout(4200);

    // Beat 4: Mission 02 Precedence Flip (+467 tokens PIL-RFC-042) (~9.0s)
    await smoothClick(
      page,
      'button:has-text("Advance to Mission 02: Precedence Flip")',
      280,
    );
    await page.evaluate(() =>
      window.scrollTo({ top: 0, behavior: "instant" }),
    );
    await setCaption(
      page,
      "#168A57",
      "BEAT 04 · PRECEDENCE FLIP",
      "Identical 1.65M trace + 1 dated RFC (+467 tokens, 0.028%) flips verdict → SHIP 98%",
      "L2-0410 SUPERSEDES PR #5552",
    );
    await page.waitForTimeout(2100);
    await smoothClick(page, 'button:has-text("Hold for Review")', 280);
    await page.waitForTimeout(3600);

    // Beat 5: Mission 03 2-Hop Vocabulary Gap — Breaks 96K + rg Agent (~10.5s)
    await smoothClick(page, 'button:has-text("Advance to Mission 03: 2-Hop Gap")', 280);
    await page.evaluate(() =>
      window.scrollTo({ top: 0, behavior: "instant" }),
    );
    await setCaption(
      page,
      "#E03E36",
      "BEAT 05 · BREAKING 96K + rg",
      "2-hop governance (#5559 → #5561) uses zero diff keywords: 96K+rg fails after 13 turns",
      "96K+rg: HOLD 94% (218.6s) | Savant: SHIP 98.5%",
    );
    await page.waitForTimeout(2100);
    await smoothClick(page, 'button:has-text("Hold for Review")', 280);
    await page.waitForTimeout(2000);
    await smoothClick(page, 'button:has-text("96K + rg (2/3)")', 250);
    await page.waitForTimeout(2600);
    await smoothClick(page, 'button:has-text("SubQ SSA (3/3)")', 220);
    await page.waitForTimeout(1000);

    // Beat 6: Eval Ledger (~5.0s)
    await smoothClick(page, 'header nav button:has-text("Eval Ledger")', 280);
    await page.evaluate(() =>
      window.scrollTo({ top: 0, behavior: "instant" }),
    );
    await setCaption(
      page,
      "#168A57",
      "BEAT 06 · EVAL LEDGER",
      "3/3 SubQ SSA vs 2/3 96K+rg vs 0/3 BM25 RAG across 1.65M uncompacted tokens",
      "99.997% cache hit · 1.43s Snap 1.3",
    );
    await page.waitForTimeout(4200);

    // Beat 7: Remand Writ Product Quickstart (~5.2s)
    await smoothScrollTo(page, "#remand-writ-install");
    await setCaption(
      page,
      "#2450D6",
      "BEAT 07 · REMAND WRIT",
      "Drop-in verification product: uvx CLI + GitHub Action with Sealed Replay, in-toto v1 & SARIF",
      "Dewars30/remand@main · remand-theta.vercel.app",
    );
    await smoothClick(page, 'button[data-copy-target="cli"]', 300);
    await page.waitForTimeout(4400);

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
