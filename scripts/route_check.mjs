// Deep links and replay wording: an unknown mission URL never shows another mission's proof,
// and a game round's recording agrees with the replay result shown on the round.
// Usage: node scripts/route_check.mjs [url]   (serve web/dist first)
import fs from "node:fs";
import { createRequire } from "node:module";
import os from "node:os";
import path from "node:path";

const require = createRequire(new URL("../web/package.json", import.meta.url));
const { chromium } = require("playwright-core");
const url = process.argv[2] ?? "http://127.0.0.1:4173/";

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
  if (!ok) {
    failures.push(msg);
    console.error(`FAIL ${msg}`);
  } else console.log(`ok   ${msg}`);
};

const browser = await chromium.launch({ executablePath: chromiumPath() });
const page = await (await browser.newContext({ viewport: { width: 390, height: 844 } })).newPage();
page.on("pageerror", e => check(false, `page error ${e.message}`));
const go = async hash => {
  await page.goto(new URL(`/${hash}`, url).toString(), { waitUntil: "networkidle" });
  await page.reload({ waitUntil: "networkidle" });
};

for (const id of ["e6_briefcase_2085", "r4_nbgrader_1071", "mission_02_flip_v2", "nope"]) {
  await go(`#/mission/${id}`);
  await page.getByRole("heading", { name: "This record isn't available here" }).waitFor({ timeout: 10000 });
  const body = await page.locator("body").innerText();
  check(!/Pre-flight|Rule on this handoff|Merge it|Hold it/i.test(body), `#/mission/${id}: no other mission's proof`);
  check((await page.getByRole("link", { name: "Play the game" }).count()) === 1, `#/mission/${id}: links offered`);
}
await go("#/mission");
await page.locator('[aria-label*="live Snap 1.3 probe"]').waitFor({ timeout: 15000 });
check(!(await page.getByText("This record isn't available here").count()), "#/mission (unspecified) opens the default mission");

// Round 1 has a published receipt: the recording must show it, not "no receipt".
await go("#/");
await page.getByRole("button", { name: /^Play:/ }).click();
await page.getByRole("button", { name: /Hold it/ }).waitFor();
await page.waitForFunction(() => document.querySelector('[aria-label^="Hold it"]')?.disabled === false);
await page.getByRole("button", { name: /Hold it/ }).click();
await page.getByRole("button", { name: /Watch how each AI decided/ }).click();
await page.getByText(/Docker replay/).first().waitFor({ timeout: 15000 });
const watch = await page.locator("body").innerText();
check(!/no replay receipt is published/.test(watch), "round 1 recording does not claim there is no receipt");
check(/Docker replay · receipt records durations/.test(watch), "round 1 recording shows the published receipt steps");

await browser.close();
if (failures.length) {
  console.error(`${failures.length} failure(s)`);
  process.exit(1);
}
console.log("route check: all passed");
