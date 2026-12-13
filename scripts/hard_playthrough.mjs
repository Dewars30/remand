// Play hard mode ("can you beat a coin?") at 390 and 1440 with three strategies (all fake,
// all real, the right calls), check every score against hard.json, screenshot each screen,
// check the /h/<n>.html share pages and the offer from the main score card.
// Usage: node scripts/hard_playthrough.mjs [url] [--video]   (serve web/dist first)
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

const hard = JSON.parse(fs.readFileSync(path.join(ROOT, "web/public/traces/hard.json"), "utf8"));
const cards = hard.cards;
const N = cards.length;
const fmt = n => String(Math.round(n * 10) / 10);
const COIN_LINE =
  "These are real PRs where only hidden tests reveal the bug. In our pre-registered replication every model, ours included, was near chance here. That's why remand-writ runs the upstream tests before any model reads anything.";

function chromiumPath() {
  const root = path.join(os.homedir(), "Library/Caches/ms-playwright");
  for (const entry of fs.readdirSync(root).sort().reverse()) {
    const exe = path.join(root, entry, "chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing");
    if (entry.startsWith("chromium-") && fs.existsSync(exe)) return exe;
  }
  throw new Error("No cached Playwright Chromium found");
}

const STRATEGIES = { fake: () => "HOLD", real: () => "SHIP", correct: c => c.truth };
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
  page.on("pageerror", e => fail(`${width}/${strategy}: page error ${e.message}`));
  page.on("console", m => m.type() === "error" && fail(`${width}/${strategy}: console ${m.text()}`));
  const tag = `hard-${width}-${strategy}`;
  const shot = async name => shots && page.screenshot({ path: path.join(outDir, `${tag}-${name}.png`), fullPage: true });
  const pause = ms => (video ? page.waitForTimeout(ms) : Promise.resolve());

  await page.goto(new URL("/#/hard", url).toString(), { waitUntil: "networkidle" });
  await page.evaluate(() => sessionStorage.clear());
  await page.reload({ waitUntil: "networkidle" });
  await shot("00-intro");
  await pause(1500);
  await page.getByRole("button", { name: /^Start:/ }).click();

  const answers = {};
  for (const [i, c] of cards.entries()) {
    const n = String(i + 1).padStart(2, "0");
    const pick = STRATEGIES[strategy](c);
    answers[c.card_id] = pick;
    await page.locator(`#title-${c.card_id}`).waitFor();
    await shot(`${n}-card`);
    await pause(video ? 1300 : 0);
    if (keyboard) await page.keyboard.press(pick === "HOLD" ? "f" : "r");
    else await page.getByRole("button", { name: pick === "HOLD" ? /Fake green/ : /Real green/ }).click();
    const reveal = page.locator(`#reveal-${c.card_id}`);
    await reveal.waitFor();
    const text = (await reveal.innerText()).toLowerCase();
    const want = (pick === c.truth ? "you got it." : "not this time.") + ` it was a ${c.truth === "HOLD" ? "fake green" : "real green"}.`;
    if (!text.replace(/\s+/g, " ").startsWith(want)) fail(`${tag} ${c.card_id}: reveal "${text}" does not start "${want}"`);
    const section = page.locator("section", { has: reveal });
    const body = await section.innerText();
    for (const [who, t] of [["Remand", c.arms.C], ["Search agent", c.arms.B1], ["Savant alone", c.arms.S_FULL]]) {
      const counts = [...new Set(t.verdicts)].map(v => [v, t.verdicts.filter(x => x === v).length]).sort((a, b) => b[1] - a[1]);
      const line = `${counts[0][0]} in ${counts[0][1]} of ${t.verdicts.length} run${t.verdicts.length === 1 ? "" : "s"}`;
      if (!body.includes(who) || !body.includes(line)) fail(`${tag} ${c.card_id}: ${who} line "${line}" missing`);
    }
    if (!body.includes("A coin")) fail(`${tag} ${c.card_id}: coin row missing`);
    await shot(`${n}-reveal`);
    await pause(video ? 1500 : 0);
    if (keyboard) {
      await reveal.focus();
      await page.keyboard.press("Enter");
    } else {
      await page.getByRole("button", { name: /Next card|See my score/ }).click();
    }
  }
  const you = cards.filter(c => answers[c.card_id] === c.truth).length;
  const S = hard.scores;
  const head = (await page.locator("h2.sr-only").innerText()).trim();
  const wantHead = `Your score: ${you} out of ${N}. Remand ${fmt(S.remand)}, search agent ${fmt(S.grep_agent)}, a coin ${fmt(S.coin)}.`;
  if (head !== wantHead) fail(`${tag}: score heading "${head}" != "${wantHead}"`);
  if (!(await page.getByText(COIN_LINE, { exact: true }).count())) fail(`${tag}: the null-result line is missing or reworded`);
  const grp = await page.getByRole("group", { name: "Scoreboard" }).innerText();
  for (const who of ["You", "Remand", "Search agent", "A coin"]) if (!grp.includes(who)) fail(`${tag}: scoreboard lacks ${who}`);
  const x = new URL(await page.getByRole("link", { name: /Share my result/ }).getAttribute("href"));
  if (x.host !== "x.com" || !x.searchParams.get("url")?.endsWith(`/h/${you}`)) fail(`${tag}: share link ${x}`);
  if (!x.searchParams.get("text")?.includes("#BuiltWithSavant @subquadratic")) fail(`${tag}: share text lacks tags`);
  const ch = new URL(await page.getByRole("link", { name: /Challenge a friend/ }).getAttribute("href"));
  if (/\d\/\d/.test(ch.searchParams.get("text") ?? "") || ch.searchParams.get("url")?.includes("/h/")) fail(`${tag}: challenge link carries a score`);
  await pause(2500);
  await shot("90-score");
  const v = video ? page.video() : null;
  await context.close();
  if (v) {
    const dest = path.join(outDir, "playthrough-hard-390.webm");
    await v.saveAs(dest);
    await v.delete();
    console.log(`video: ${path.relative(ROOT, dest)}`);
  }
  console.log(`${tag}: you ${you}/${N} ok`);
}

async function sharePages(browser) {
  for (let n = 0; n <= N; n++) {
    const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
    const page = await ctx.newPage();
    await page.goto(new URL(`/h/${n}.html`, url).toString(), { waitUntil: "networkidle" });
    try {
      await page.getByText(`A friend scored ${n}/${N}. Your turn.`).waitFor({ timeout: 5000 });
      await page.getByRole("button", { name: /^Start:/ }).waitFor({ timeout: 5000 });
    } catch {
      fail(`/h/${n}.html did not land on hard mode (at ${page.url()})`);
    }
    const raw = await (await ctx.request.get(new URL(`/h/${n}.html`, url).toString())).text();
    const og = /<meta property="og:image" content="([^"]*)"/.exec(raw)?.[1];
    if (og !== `https://remand-theta.vercel.app/og/hard-score-${n}.png`) fail(`/h/${n}.html og:image ${og}`);
    await ctx.close();
  }
}

async function offerFromGame(browser) {
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } });
  const page = await ctx.newPage();
  await page.goto(url, { waitUntil: "networkidle" });
  await page.evaluate(() => sessionStorage.clear());
  const game = JSON.parse(fs.readFileSync(path.join(ROOT, "web/public/traces/game.json"), "utf8"));
  const rounds = game.rounds;
  await page.reload({ waitUntil: "networkidle" });
  await page.getByRole("button", { name: /^Play:/ }).click();
  for (const r of rounds) {
    await page.locator(`#title-${r.case_id}`).waitFor();
    await page.waitForFunction(() => document.querySelector('[aria-label^="Merge it"]')?.disabled === false);
    await page.keyboard.press(r.scored ? (r.ground_truth === "SHIP" ? "m" : "h") : "c");
    await page.locator(`#reveal-${r.case_id}`).waitFor();
    await page.getByRole("button", { name: /Next case|Bonus round|See my score/ }).last().click();
  }
  const link = page.getByRole("link", { name: new RegExp(`Hard mode: ${N} real PRs where every model was near a coin flip`) });
  if (!(await link.count())) fail("the main score card does not offer hard mode");
  else {
    await link.click();
    await page.getByRole("heading", { name: /Hard mode: can you beat a coin/ }).waitFor({ timeout: 5000 }).catch(() => fail("the offer did not open hard mode"));
  }
  await ctx.close();
}

const browser = await chromium.launch({ executablePath: chromiumPath() });
try {
  if (wantVideo) {
    await play(browser, { width: 390, strategy: "correct", shots: false, video: true, keyboard: false });
  } else {
    for (const width of [390, 1440]) {
      for (const strategy of Object.keys(STRATEGIES)) {
        await play(browser, { width, strategy, shots: strategy === "correct", video: false, keyboard: width === 1440 && strategy !== "fake" });
      }
    }
    await sharePages(browser);
    await offerFromGame(browser);
  }
} finally {
  await browser.close();
}
if (failures.length) {
  console.error(`${failures.length} failure(s)`);
  process.exit(1);
}
console.log("hard-mode play-through: all checks passed");
