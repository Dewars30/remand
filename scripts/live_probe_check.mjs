// End-to-end check of the Live API dialog against the real SubQ API.
// Reads SUBQ_API_KEY from the environment (run it as `doppler run -- node scripts/live_probe_check.mjs`),
// types it into the dialog, sends one real Snap request and checks that the timeline and the result come
// from that request. The key is never printed, logged or captured: screenshots are taken only while the
// field is empty, and every line written to stdout is passed through redact().
// Usage: node scripts/live_probe_check.mjs [url] [--bad-key]   (--bad-key sends a fake key instead)
import fs from "node:fs";
import { createRequire } from "node:module";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(new URL("../web/package.json", import.meta.url));
const { chromium } = require("playwright-core");
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const args = process.argv.slice(2);
const url = args.find(a => !a.startsWith("--")) ?? "http://127.0.0.1:4173/";
const badKey = args.includes("--bad-key");
const key = badKey ? "subq_not_a_real_key_0000" : process.env.SUBQ_API_KEY;
if (!key) {
  console.error("SUBQ_API_KEY is not set (run through doppler run --)");
  process.exit(2);
}
const redact = s => String(s).split(key).join("[REDACTED]").replace(/(sk|subq)[-_][A-Za-z0-9_-]{8,}/g, "[REDACTED]");
const log = (...a) => console.log(redact(a.join(" ")));
const outDir = path.join(ROOT, "data/private/game_shots");
fs.mkdirSync(outDir, { recursive: true });

function chromiumPath() {
  const root = path.join(os.homedir(), "Library/Caches/ms-playwright");
  for (const entry of fs.readdirSync(root).sort().reverse()) {
    const exe = path.join(root, entry, "chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing");
    if (entry.startsWith("chromium-") && fs.existsSync(exe)) return exe;
  }
  throw new Error("No cached Playwright Chromium found");
}

const failures = [];
const check = (ok, msg) => {
  log(ok ? "ok  " : "FAIL", msg);
  if (!ok) failures.push(msg);
};

const browser = await chromium.launch({ executablePath: chromiumPath() });
try {
  const page = await (await browser.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  page.on("pageerror", e => log("pageerror:", e.message));
  const calls = [];
  page.on("request", r => r.url().includes("api.subq.ai") && calls.push(`${r.method()} ${r.url()}`));
  page.on("response", r => r.url().includes("api.subq.ai") && calls.push(`  -> ${r.status()} cors=${r.headers()["access-control-allow-origin"] ?? "none"}`));
  page.on("requestfailed", r => r.url().includes("api.subq.ai") && calls.push(`  -> failed: ${r.failure()?.errorText}`));

  await page.goto(new URL("/#/mission/mission_01_organic", url).toString(), { waitUntil: "networkidle" });
  await page.getByRole("button", { name: /Run a live Snap 1.3 probe/ }).first().click();
  const dialog = page.getByRole("dialog");
  await dialog.waitFor();
  const field = dialog.locator('input[type="password"]');
  await field.fill(key);
  await dialog.getByRole("button", { name: /Run live probe/ }).click();
  check((await field.inputValue()) === "", "the key field is cleared as soon as the request is sent");
  await page.screenshot({ path: path.join(outDir, "live-probe-sent.png") });

  const result = dialog.locator("pre");
  const alert = dialog.locator("div.font-mono-tabular").filter({ hasText: /HTTP|rejected|Live mode/ });
  await Promise.race([result.waitFor({ timeout: 60000 }), alert.first().waitFor({ timeout: 60000 })]);
  log("api calls:", calls.join(" | "));

  if (badKey) {
    const text = await alert.first().innerText();
    log("error shown:", text);
    check(/rejected|check the key/i.test(text), "a rejected key gets a clear message, not a generic failure");
  } else {
    const body = await result.innerText();
    check(/"answers"/.test(body), "the result renders the real answers");
    check(!body.includes(key), "the key does not appear in the result");
    const lane = await dialog.getByText("Snap 1.3 live call").count();
    check(lane > 0, "the timeline has the live call lane");
    const headers = await dialog.getByText("Response headers").count();
    check(headers > 0, "the timeline has the response-headers lane");
    const usage = await dialog.getByText(/^usage:/).first().innerText();
    log(usage);
    check(/input_tokens=/.test(usage), "usage comes from the response");
    const clock = await dialog.getByText(/\/ \d+:\d\d\.\d/).first().innerText().catch(() => "");
    log("timeline clock:", clock);
    const answers = JSON.parse(body).answers ?? {};
    log("answers:", JSON.stringify(Object.fromEntries(Object.entries(answers).map(([k, v]) => [k, v?.answer ?? v]))));
    await page.screenshot({ path: path.join(outDir, "live-probe-result.png") });
  }
  const dom = await page.content();
  check(!dom.includes(key), "the key is nowhere in the page after the request");
} finally {
  await browser.close();
}
if (failures.length) {
  log(`${failures.length} failure(s)`);
  process.exit(1);
}
log("live probe check: passed");
