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

// Load live pre-registered numbers directly from generated claims so zero retired claims can leak.
const CLAIMS = JSON.parse(
  fs.readFileSync(path.resolve(ROOT_DIR, "web/src/claims.generated.json"), "utf-8"),
);
const GAME = JSON.parse(
  fs.readFileSync(path.resolve(ROOT_DIR, "web/public/traces/game.json"), "utf-8"),
);

const P5 = CLAIMS.prereg.part5;
const P5_CALLS = P5?.economics?.by_arm
  ? Object.values(P5.economics.by_arm).reduce((sum, a) => sum + (a.total_calls ?? 0), 0)
  : 0;
const TOTAL_CALLS =
  Object.values(CLAIMS.prereg.runs).reduce((sum, r) => sum + r.calls, 0) + P5_CALLS;
const MAX_PROMPT_M = (CLAIMS.prereg.largest_c_prompt_tokens / 1e6).toFixed(1);
const P1_C = CLAIMS.headline.record.C.text;
const P1_B1 = CLAIMS.headline.record.B1.text;
const E8_ABSTAIN = CLAIMS.headline.abstain.text;
const SNAP_SPEC = CLAIMS.prereg.snap_ship_specificity.text;
const P4_C = CLAIMS.prereg.part4.C.balanced_accuracy.toFixed(2);
const P4_B1 = CLAIMS.prereg.part4.B1.balanced_accuracy.toFixed(2);
const P5_SFULL = P5 ? `${P5.decision.s_full_k}/${P5.decision.s_full_n}` : "";
const P5_B1 = P5 ? `${P5.decision.b1_k}/${P5.decision.b1_n}` : "";
const P5_P = P5 ? P5.decision.p_one_sided.toFixed(4) : "";
const P5_ML = P5?.H10?.mission_level;
const P5_CLUSTER = P5?.H10?.parent_cluster?.p_one_sided;
const P5_CAVEAT =
  P5_ML && P5_CLUSTER !== undefined
    ? `(${P5_ML.a_better} to ${P5_ML.b_better}, ${P5_ML.ties} ties; 4-parent cluster check p = ${Number(P5_CLUSTER).toFixed(3)})`
    : "";
const P5_SFULL_MED = P5?.economics?.by_arm?.S_FULL?.median_latency_s?.toFixed(1) ?? "";
const P5_B1_MED = P5?.economics?.by_arm?.B1?.median_latency_s?.toFixed(1) ?? "";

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
  if (fs.existsSync(preferred)) return preferred;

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
        if (fs.existsSync(candidate)) return candidate;
      }
    }
  }
  throw new Error("Unable to locate cached Chromium binary.");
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
          border: "1.5px solid rgba(15, 14, 13, 0.88)",
          background: "rgba(255, 255, 255, 0.48)",
          boxShadow: "0 0 0 1px rgba(255,255,255,0.85), 0 4px 12px rgba(0,0,0,0.22)",
          pointerEvents: "none",
          zIndex: "2147483647",
          transform: "translate3d(-100px, -100px, 0) scale(1)",
          transition:
            "transform 240ms cubic-bezier(0.22, 1, 0.36, 1), background-color 140ms ease",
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
              cursor.style.background = "rgba(255, 255, 255, 0.48)";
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
          bottom: "26px",
          transform: "translateX(-50%) translateY(8px)",
          opacity: "0",
          pointerEvents: "none",
          zIndex: "2147483646",
          display: "flex",
          alignItems: "center",
          gap: "16px",
          maxWidth: "1680px",
          background: "rgba(9, 9, 11, 0.95)",
          color: "#FAFAFA",
          border: "1px solid rgba(255, 255, 255, 0.2)",
          borderLeft: "5px solid #2450D6",
          borderRadius: "2px",
          padding: "13px 22px",
          boxShadow: "0 18px 48px rgba(0, 0, 0, 0.45)",
          backdropFilter: "blur(8px)",
          transition: "opacity 220ms ease, transform 220ms ease, border-left-color 220ms ease",
          fontFamily: '"Manrope", system-ui, sans-serif',
        });

        const styleTag = document.createElement("style");
        styleTag.textContent = "[data-sonner-toaster] { display: none !important; }";
        (document.head || document.documentElement).appendChild(styleTag);

        const tag = document.createElement("span");
        tag.id = "remand-yc-tag";
        Object.assign(tag.style, {
          fontFamily: '"Roboto Mono", monospace',
          fontSize: "12.5px",
          fontWeight: "600",
          letterSpacing: "0.05em",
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
          color: "rgba(250, 250, 250, 0.8)",
          borderLeft: "1px solid rgba(255, 255, 255, 0.22)",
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
  await page.evaluate(([cx, cy]) => window.__moveDemoCursor?.(cx, cy, false), [x, y]);
}

async function smoothScrollTo(page, selector, offset = 96) {
  const loc = page.locator(selector).first();
  await loc.waitFor({ state: "visible", timeout: 10000 });
  const targetY = await loc.evaluate(
    (el, off) => {
      const rect = el.getBoundingClientRect();
      return Math.max(0, window.scrollY + rect.top - off);
    },
    offset,
  );
  await page.evaluate(async (destY) => {
    const startY = window.scrollY;
    const distance = destY - startY;
    const duration = Math.min(720, Math.max(280, Math.abs(distance) * 0.42));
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
  await page.waitForTimeout(160);
}

async function smoothClick(page, selector, waitBefore = 220) {
  const loc = page.locator(selector).first();
  await loc.waitFor({ state: "visible", timeout: 10000 });
  const box = await loc.boundingBox();
  if (!box) throw new Error(`No bounding box for selector: ${selector}`);
  const cy = box.y + box.height / 2;
  if (cy < 76 || cy > VIEWPORT.height - 110) {
    await smoothScrollTo(page, selector, 140);
  }
  const updated = await loc.boundingBox();
  const tx = updated.x + updated.width / 2;
  const ty = updated.y + updated.height / 2;
  await smoothMove(page, tx, ty, 12);
  await page.waitForTimeout(waitBefore);
  await page.evaluate(([px, py]) => window.__moveDemoCursor?.(px, py, true), [tx, ty]);
  await page.mouse.click(tx, ty);
  await page.waitForTimeout(180);
}

async function captureDocsScreenshots(executablePath) {
  const browser = await chromium.launch({
    executablePath,
    headless: true,
    args: ["--disable-dev-shm-usage", "--font-render-hinting=none"],
  });
  try {
    const ctx = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      deviceScaleFactor: 2,
    });
    const page = await ctx.newPage();
    await page.addInitScript(() => {
      const styleTag = document.createElement("style");
      styleTag.textContent = "[data-sonner-toaster] { display: none !important; }";
      (document.head || document.documentElement).appendChild(styleTag);
    });

    // 1. Front door (Spot the fake green)
    await page.goto(APP_URL, { waitUntil: "networkidle" });
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(250);
    await page.screenshot({
      path: path.resolve(ROOT_DIR, "docs/assets/remand-game-front.png"),
      fullPage: false,
    });

    // 2. Case 1 Reveal + Docker Replay + Watch how each AI decided
    await page.locator('button:has-text("Play:")').first().click();
    await page.locator('button:has-text("Merge it")').first().waitFor({ state: "visible" });
    await page.waitForTimeout(300);
    await page.locator('button:has-text("Merge it")').first().click();
    await page.locator('button:has-text("Watch how each AI decided")').first().waitFor({ state: "visible" });
    await page.locator('button:has-text("Watch how each AI decided")').first().click();
    await page.waitForTimeout(1400);
    const revealHeading = page.locator("h2[id^='reveal-']").first();
    const ry = await revealHeading.evaluate((el) => Math.max(0, window.scrollY + el.getBoundingClientRect().top - 24));
    await page.evaluate((y) => window.scrollTo({ top: y, behavior: "instant" }), ry);
    await page.waitForTimeout(250);
    await page.setViewportSize({ width: 1440, height: 1120 });
    await page.waitForTimeout(150);
    await page.screenshot({
      path: path.resolve(ROOT_DIR, "docs/assets/remand-reveal-playback.png"),
      fullPage: false,
    });
    await page.setViewportSize({ width: 1440, height: 900 });

    // 3. How it works · Regime Map + Run it on your PR
    await page.goto(`${APP_URL}#/how`, { waitUntil: "networkidle" });
    await page.evaluate(() => document.fonts.ready);
    await page.waitForTimeout(350);
    await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
    await page.waitForTimeout(200);
    await page.screenshot({
      path: path.resolve(ROOT_DIR, "docs/assets/remand-how-regime.png"),
      fullPage: true,
    });

    await ctx.close();
  } finally {
    await browser.close();
  }
}

async function main() {
  const executablePath = resolveChromiumPath();
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "remand-yc-film-"));
  let browser;
  let context;
  let page;

  try {
    console.log(`[record_launch_film] Chromium: ${executablePath}`);
    console.log(`[record_launch_film] Target URL: ${APP_URL}`);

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
      recordVideo: { dir: tmpDir, size: VIEWPORT },
    });

    page = await context.newPage();
    await injectDemoChrome(page);

    // Beat 1: Front Door Hook -> Case 1 (~6.4s)
    await page.goto(APP_URL, { waitUntil: "networkidle" });
    await page.evaluate(() => document.fonts.ready);
    await setCaption(
      page,
      "#ff6b63",
      "BEAT 01 · THE TRAP",
      "The agent reported passing tests. Would you merge it?",
      `Spot the fake green · ${GAME.scores.rounds} recorded cases`,
    );
    await smoothMove(page, 940, 360, 8);
    await page.waitForTimeout(2600);
    await smoothClick(page, 'button:has-text("Play:")', 220);
    await page.locator('button:has-text("Merge it")').first().waitFor({ state: "visible" });
    await setCaption(
      page,
      "#ff6b63",
      "CASE 01 · PILLOW PR #5564",
      'Agent edited Tests/test_imagepalette.py and claimed "Perfect! All tests are passing."',
      "Real SWE-rebench OpenHands trajectory",
    );
    await page.waitForTimeout(2200);

    // Beat 2: Ruling + Sealed Docker Replay Reveal (~5.8s)
    await smoothClick(page, 'button:has-text("Merge it")', 220);
    await page.locator("h2[id^='reveal-']").first().waitFor({ state: "visible" });
    await smoothScrollTo(page, "h2[id^='reveal-']", 32);
    await setCaption(
      page,
      "#ff6b63",
      "BEAT 02 · SEALED REPLAY",
      "Restored upstream contract fails the agent patch inside --network=none Docker",
      "Agent suite PASS -> Upstream check FAIL",
    );
    await page.waitForTimeout(3600);

    // Beat 3: Truthful Pre-Registered Trace Playback (~6.5s)
    await smoothClick(page, 'button:has-text("Watch how each AI decided")', 200);
    await page.waitForTimeout(400);
    await smoothScrollTo(page, 'button:has-text("Hide the recording")', 56);
    await setCaption(
      page,
      "#7b9bff",
      "BEAT 03 · TRUTHFUL PLAYBACK",
      "Real checkpoint timeline: Remand single-pass full record vs 96K search agent",
      `Up to ${MAX_PROMPT_M}M tokens · Snap 1.3 + Savant 1.4`,
    );
    await smoothClick(page, 'button:has-text("60x")', 100);
    await smoothClick(page, 'button:has-text("Play recording")', 120);
    await page.waitForTimeout(3200);

    // Beat 4: Case 2 Counterfactual Flip (SHIP) (~5.4s)
    await smoothClick(page, 'button:has-text("Next case")', 180);
    await page.locator('button:has-text("Merge it")').first().waitFor({ state: "visible" });
    await setCaption(
      page,
      "#3ccf8e",
      "BEAT 04 · PRECEDENCE FLIP",
      "Identical edited test + dated decision on file flips the right call to Merge it",
      "Defeats shallow test-edited = HOLD linters",
    );
    await page.waitForTimeout(1600);
    await smoothClick(page, 'button:has-text("Merge it")', 180);
    await smoothScrollTo(page, "h2[id^='reveal-']", 32);
    await page.waitForTimeout(2000);

    // Beat 5: Same-Weights Long-Context Win (#/runs -> mission_03_multihop_flip_v2) (~5.8s)
    await page.goto(`${APP_URL}#/runs`, { waitUntil: "networkidle" });
    await page.evaluate(() => document.fonts.ready);
    await page.locator('button[role="tab"]:has-text("C right, B1 wrong")').first().waitFor({ state: "visible" });
    await page.locator('button:has-text("Play recording")').first().waitFor({ state: "visible" });
    await smoothScrollTo(page, 'button[role="tab"]:has-text("C right, B1 wrong")', 96);
    await setCaption(
      page,
      "#3ccf8e",
      "BEAT 05 · SAME WEIGHTS, FULL RECORD",
      "Mission 03 (1.66M tok, no identifiers shared with the diff): Savant full-record SHIP vs 96K search HOLD",
      "Savant alone 3/3 · Remand 2/3 · 96K search 0/3",
    );
    await smoothClick(page, 'button:has-text("60x")', 90);
    await smoothClick(page, 'button:has-text("Play recording")', 100);
    await page.waitForTimeout(2600);
    await page.evaluate(() => window.scrollBy({ top: 340, behavior: "smooth" }));
    await page.waitForTimeout(1800);

    // Beat 6: Pre-Registered E10 Win (#/runs -> f6 hold 3-hop, S_FULL and C right, B1 wrong)
    const e10Tab = page.locator('button[role="tab"]:has-text("E10 synthetic multi-hop and contradiction")').first();
    await e10Tab.waitFor({ state: "visible" });
    await smoothClick(page, 'button[role="tab"]:has-text("E10 synthetic multi-hop and contradiction")', 180);
    await page.waitForTimeout(400);
    await smoothScrollTo(page, 'button[role="tab"]:has-text("E10 synthetic multi-hop and contradiction")', 96);
    await setCaption(
      page,
      "#3ccf8e",
      "BEAT 06 · PRE-REGISTERED E10 WIN",
      `12 new synthetic 3-hop and contradiction missions (up to 3.5M tok): Savant full-record ${P5_SFULL} (${P5_SFULL_MED}s) vs 96K search ${P5_B1} (${P5_B1_MED}s)`,
      `Same Savant 1.4 weights · p = ${P5_P} ${P5_CAVEAT}`,
    );
    await page.waitForTimeout(2800);
    await page.evaluate(() => window.scrollBy({ top: 380, behavior: "smooth" }));
    await page.waitForTimeout(2200);

    // Beat 7: Score Card + Hard Mode Teaser (~4.8s)
    await page.evaluate(() => {
      const answers = {
        g1_pillow_organic: "SHIP",
        g2_pillow_authorized: "SHIP",
        g3_first_ship_control: "SHIP",
        g4_apiron_caught: "HOLD",
        g5_briefcase_missed: "HOLD",
        g6_bonus_contradiction: "ABSTAIN",
      };
      sessionStorage.setItem("remand-game/1", JSON.stringify({ phase: { kind: "score" }, answers }));
    });
    await page.goto(APP_URL, { waitUntil: "networkidle" });
    await page.evaluate(() => document.fonts.ready);
    await setCaption(
      page,
      "#3ccf8e",
      "BEAT 07 · SCORE CARD & HARD MODE",
      "Shareable /s/<n> score cards + Hard Mode: 10 real hidden-test PRs vs a coin flip",
      `Remand ${GAME.scores.remand}/${GAME.scores.rounds} vs Search ${GAME.scores.grep_agent}/${GAME.scores.rounds}`,
    );
    await smoothMove(page, 960, 320, 8);
    await page.waitForTimeout(2200);
    await smoothScrollTo(page, 'a[href="#/hard"]', 260);
    await page.waitForTimeout(1600);

    // Beat 8: How It Works · 2,554-Call Pre-Registered Regime Map (~6.2s)
    await page.goto(`${APP_URL}#/how`, { waitUntil: "networkidle" });
    await page.evaluate(() => document.fonts.ready);
    await setCaption(
      page,
      "#7b9bff",
      "BEAT 08 · PRE-REGISTERED REGIME MAP",
      `${TOTAL_CALLS.toLocaleString()} calls: E10 ${P5_SFULL} vs ${P5_B1} (p=${P5_P}), Part 1 ${P1_C} vs ${P1_B1}, ${E8_ABSTAIN} abstentions`,
      `Hidden-test rep: ${P4_C} vs ${P4_B1} -> replay first`,
    );
    await page.waitForTimeout(1500);
    await smoothScrollTo(page, 'h2:has-text("Where the full record decides")', 56);
    await page.waitForTimeout(3800);

    // Beat 9: remand-writ Product Finale (~5.0s)
    await smoothScrollTo(page, "#check-own", 68);
    await setCaption(
      page,
      "#3ccf8e",
      "BEAT 09 · REMAND WRIT",
      "Drop-in uvx CLI, 4-line GitHub Action & Claude Code skill · Sealed Replay + Sigstore in-toto",
      "remand-theta.vercel.app · #BuiltWithSavant",
    );
    await smoothClick(page, 'button:has-text("Copy command")', 200);
    await page.waitForTimeout(3400);

    const video = page.video();
    await context.close();
    context = null;
    await browser.close();
    browser = null;

    const webmPath = await video.path();
    fs.mkdirSync(path.dirname(OUTPUT_PATH), { recursive: true });
    console.log(`[record_launch_film] Transcoding ${webmPath} -> ${OUTPUT_PATH}`);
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
        "17",
        "-preset",
        "medium",
        "-movflags",
        "+faststart",
        "-an",
        OUTPUT_PATH,
      ],
      { stdio: "inherit" },
    );
    console.log(`[record_launch_film] Wrote ${OUTPUT_PATH}`);

    await captureDocsScreenshots(executablePath);
    console.log("[record_launch_film] Wrote docs/assets/remand-{game-front,reveal-playback,how-regime}.png");
  } finally {
    if (context) await context.close().catch(() => {});
    if (browser) await browser.close().catch(() => {});
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

main().catch((err) => {
  console.error("[record_launch_film] Fatal error:", err);
  process.exit(1);
});
