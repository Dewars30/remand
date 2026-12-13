// Play "Spot the fake green" end to end at 390 and 1440 with three strategies
// (all Merge, all Hold, the right calls), screenshot every screen, and check the score
// screen against game.json. Optionally records one mobile play-through as video.
// Usage: node scripts/game_playthrough.mjs [url] [--video]
// Writes data/private/game_shots/ (gitignored). Exits 1 on any mismatch or page error.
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
const wantVideo = args.includes("--video");
const outDir = path.join(ROOT, "data/private/game_shots");
fs.mkdirSync(outDir, { recursive: true });

const game = JSON.parse(fs.readFileSync(path.join(ROOT, "web/public/traces/game.json"), "utf8"));
const scored = game.rounds.filter(r => r.scored);
const bonus = game.rounds.find(r => !r.scored);
const TOTAL = scored.length;

function chromiumPath() {
  const root = path.join(os.homedir(), "Library/Caches/ms-playwright");
  for (const entry of fs.readdirSync(root).sort().reverse()) {
    if (!entry.startsWith("chromium-")) continue;
    const exe = path.join(root, entry, "chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing");
    if (fs.existsSync(exe)) return exe;
  }
  throw new Error("No cached Playwright Chromium found");
}

const KEY = { SHIP: "m", HOLD: "h", ABSTAIN: "c" };
const STRATEGIES = {
  merge: () => "SHIP",
  hold: () => "HOLD",
  correct: r => r.ground_truth,
};

const failures = [];
const fail = msg => {
  failures.push(msg);
  console.error(`FAIL ${msg}`);
};

async function play(browser, { width, strategy, shots, video, keyboard }) {
  const context = await browser.newContext({
    viewport: { width, height: width === 390 ? 844 : 900 },
    deviceScaleFactor: width === 390 ? 2 : 1,
    hasTouch: width === 390,
    ...(video ? { recordVideo: { dir: outDir, size: { width: 390, height: 844 } } } : {}),
  });
  const page = await context.newPage();
  page.on("pageerror", err => fail(`${width}/${strategy}: page error ${err.message}`));
  page.on("console", msg => msg.type() === "error" && fail(`${width}/${strategy}: console ${msg.text()}`));
  const tag = `${width}-${strategy}`;
  const shot = async name => shots && page.screenshot({ path: path.join(outDir, `${tag}-${name}.png`), fullPage: true });
  const pause = ms => (video ? page.waitForTimeout(ms) : Promise.resolve());

  await page.goto(url, { waitUntil: "networkidle" });
  await page.evaluate(() => sessionStorage.clear());
  await page.reload({ waitUntil: "networkidle" });
  await shot("00-intro");
  await pause(1500);
  await page.getByRole("button", { name: /^Play:/ }).click();

  const answers = {};
  const rounds = [...scored, ...(bonus ? [bonus] : [])];
  for (const [i, r] of rounds.entries()) {
    const n = String(i + 1).padStart(2, "0");
    const ruling = r.scored ? STRATEGIES[strategy](r) : r.ground_truth;
    answers[r.case_id] = ruling;
    await page.locator(`#title-${r.case_id}`).waitFor();
    await page.getByRole("button", { name: /Merge it/ }).waitFor();
    await page.waitForFunction(() => document.querySelector('[aria-label^="Merge it"]')?.disabled === false);
    if (shots) {
      await shot(`${n}-case`);
      if (i === 0) {
        await page.getByText("Open the evidence").first().click();
        await page.getByRole("button", { name: /Read the record/ }).first().click();
        await shot(`${n}-case-evidence-open`);
      }
    }
    await pause(video ? 1800 : 0);
    if (keyboard) await page.keyboard.press(KEY[ruling]);
    else await page.getByRole("button", { name: new RegExp(ruling === "SHIP" ? "Merge it" : ruling === "HOLD" ? "Hold it" : "Can't tell") }).click();
    const reveal = page.locator(`#reveal-${r.case_id}`);
    await reveal.waitFor();
    const right = ruling === r.ground_truth;
    const text = (await reveal.innerText()).toLowerCase();
    const verdictWord = right ? "you got it." : "not this time.";
    if (!text.startsWith(verdictWord)) fail(`${tag} ${r.case_id}: reveal heading "${text}" does not start "${verdictWord}"`);
    if (r.scored && r.remand !== r.ground_truth) {
      const missed = await page.getByText("Even the AI missed this one.").count();
      if (!missed) fail(`${tag} ${r.case_id}: Remand's loss is not labelled`);
    }
    if (!r.grep_agent && !(await page.getByText("Did not run on this case.").count())) fail(`${tag} ${r.case_id}: missing "Did not run"`);
    await shot(`${n}-reveal`);
    if (shots && i === 0) {
      await page.getByRole("button", { name: /Watch how each AI decided/ }).click();
      await page.getByText(/record the search agent's tool hit/).first().waitFor({ timeout: 15000 });
      await page.waitForTimeout(800);
      await shot(`${n}-reveal-watch`);
    }
    await pause(video ? 2400 : 0);
    if (keyboard) {
      await reveal.focus();
      await page.keyboard.press("Enter");
    } else {
      await page.getByRole("button", { name: /Next case|Bonus round|See my score/ }).last().click();
    }
  }

  const expected = scored.filter(r => answers[r.case_id] === r.ground_truth).length;
  const heading = await page.locator("h2.sr-only").innerText();
  const want = `Your score: ${expected} out of ${TOTAL}. Remand ${game.scores.remand}, search agent ${game.scores.grep_agent}.`;
  if (heading.trim() !== want) fail(`${tag}: score heading "${heading}" != "${want}"`);
  const always = await page.getByText(`Always choosing Hold would score ${game.scores.always_hold}/${TOTAL}.`).count();
  if (!always) fail(`${tag}: always-hold line missing`);
  const xHref = await page.getByRole("link", { name: /Share my result/ }).getAttribute("href");
  const xUrl = new URL(xHref);
  if (xUrl.host !== "x.com" || !xUrl.searchParams.get("url")?.endsWith(`/s/${expected}`)) fail(`${tag}: share link ${xHref}`);
  if (!xUrl.searchParams.get("text")?.includes("#BuiltWithSavant @subquadratic")) fail(`${tag}: share text lacks tags`);
  const challenge = new URL(await page.getByRole("link", { name: /Challenge a friend/ }).getAttribute("href"));
  if (/\d\/\d/.test(challenge.searchParams.get("text") ?? "") || challenge.searchParams.get("url")?.includes("/s/"))
    fail(`${tag}: challenge link carries a score`);
  await pause(1500);
  await shot("90-score");
  if (shots && strategy === "correct") {
    await page.getByRole("button", { name: /Check your own agent's work/ }).click();
    await page.waitForTimeout(300);
    await shot("91-check-your-own");
  }
  await pause(2000);
  const v = video ? page.video() : null;
  await context.close();
  if (v) {
    const dest = path.join(outDir, "playthrough-390.webm");
    await v.saveAs(dest);
    await v.delete();
    console.log(`video: ${path.relative(ROOT, dest)}`);
  }
  console.log(`${tag}: you ${expected}/${TOTAL} ok`);
}

async function friendLanding(browser) {
  const context = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });
  const page = await context.newPage();
  await page.goto(new URL("/?s=4", url).toString(), { waitUntil: "networkidle" });
  if (!(await page.getByText(`A friend scored 4/${TOTAL}. Your turn.`).count())) fail("?s=4 banner missing");
  await page.screenshot({ path: path.join(outDir, "390-friend-landing.png"), fullPage: true });
  // A fresh browser opening a share page lands on the game with the friend banner.
  for (let n = 0; n <= TOTAL; n++) {
    const fresh = await browser.newContext({ viewport: { width: 390, height: 844 } });
    const shared = await fresh.newPage();
    await shared.goto(new URL(`/s/${n}.html`, url).toString(), { waitUntil: "networkidle" });
    try {
      await shared.getByText(`A friend scored ${n}/${TOTAL}. Your turn.`).waitFor({ timeout: 5000 });
      await shared.getByRole("button", { name: /^Play:/ }).waitFor({ timeout: 5000 });
    } catch {
      fail(`/s/${n}.html did not land on the game (at ${shared.url()})`);
    }
    // Crawlers read the served HTML, not the page after the redirect.
    const raw = await (await fresh.request.get(new URL(`/s/${n}.html`, url).toString())).text();
    const og = /<meta property="og:image" content="([^"]*)"/.exec(raw)?.[1];
    if (og !== `https://remand-theta.vercel.app/og/score-${n}.png`) fail(`/s/${n}.html og:image ${og}`);
    await fresh.close();
  }
  await context.close();
}

async function expertPages(browser) {
  for (const width of [390, 1440]) {
    const context = await browser.newContext({ viewport: { width, height: width === 390 ? 844 : 900 } });
    const page = await context.newPage();
    page.on("pageerror", err => fail(`expert ${width}: ${err.message}`));
    for (const [hash, name] of [["#/how", "how"], ["#/runs", "runs"], ["#/ledger", "ledger"], ["#/mission/mission_01_organic", "mission"]]) {
      await page.goto(new URL(`/${hash}`, url).toString(), { waitUntil: "networkidle" });
      await page.waitForTimeout(900);
      await page.screenshot({ path: path.join(outDir, `${width}-expert-${name}.png`), fullPage: name !== "runs" });
    }
    await page.goto(new URL("/#/how", url).toString(), { waitUntil: "networkidle" });
    await page.getByRole("button", { name: /Glossary|What do these words mean/ }).click();
    await page.waitForTimeout(400);
    await page.screenshot({ path: path.join(outDir, `${width}-expert-glossary.png`) });
    await context.close();
  }
}

const browser = await chromium.launch({ executablePath: chromiumPath() });
try {
  if (wantVideo) {
    await play(browser, { width: 390, strategy: "correct", shots: false, video: true, keyboard: false });
  } else {
    for (const width of [390, 1440]) {
      for (const strategy of Object.keys(STRATEGIES)) {
        await play(browser, { width, strategy, shots: strategy === "correct", video: false, keyboard: width === 1440 && strategy !== "merge" });
      }
    }
    await friendLanding(browser);
    await expertPages(browser);
  }
} finally {
  await browser.close();
}
if (failures.length) {
  console.error(`${failures.length} failure(s)`);
  process.exit(1);
}
console.log("game play-through: all checks passed");
