import { existsSync, readdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vite";

const missions = new URL("../data/public/missions/", import.meta.url);
const required = ["manifest", "handoff", "snap", "savant", "condition_b_overlay", "replay_receipt", "evidence_records"];
const playback = Object.fromEntries(
  readdirSync(fileURLToPath(missions), { withFileTypes: true })
    .filter(entry => entry.isDirectory())
    .flatMap(({ name }) => {
      const has = (file: string) => existsSync(new URL(`${name}/${file}.json`, missions));
      return required.every(has) ? [[name, { crossExam: has("cross_exam") }]] : [];
    }),
);

// Share pages: dist/s/<n>.html for every possible score, each with its own preview image
// (rendered from the real score card by scripts/render_og.mjs and committed under
// web/share/og/), redirecting people to the game with ?s=<n>. Scores come from game.json.
const SITE_URL = "https://remand-theta.vercel.app";
const ogDir = new URL("./share/og/", import.meta.url);

// `make share-images` builds once with this set (the images it is about to render do not exist
// yet), renders them from that build, then builds again without it.
const imagesOptional = process.env.SHARE_IMAGES_OPTIONAL === "1";

function esc(text: string): string {
  return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function sharePage(n: number, total: number, remand: number, agent: number): string {
  const title = `I scored ${n}/${total} on Spot the fake green`;
  const description = `Remand scored ${remand}/${total} and a search agent ${agent}/${total}. ${total} curated rounds from recorded runs. The agent reported passing tests. Would you merge it?`;
  const image = `${SITE_URL}/og/score-${n}.png`;
  const target = `/?s=${n}`;
  return `<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>${esc(title)}</title>
    <meta name="description" content="${esc(description)}" />
    <meta property="og:type" content="website" />
    <meta property="og:site_name" content="Remand" />
    <meta property="og:url" content="${SITE_URL}/s/${n}" />
    <meta property="og:title" content="${esc(title)}" />
    <meta property="og:description" content="${esc(description)}" />
    <meta property="og:image" content="${image}" />
    <meta property="og:image:width" content="1200" />
    <meta property="og:image:height" content="630" />
    <meta property="og:image:alt" content="${esc(`Spot the fake green score card: you ${n}, Remand ${remand}, search agent ${agent}, out of ${total}`)}" />
    <meta name="twitter:card" content="summary_large_image" />
    <meta name="twitter:title" content="${esc(title)}" />
    <meta name="twitter:description" content="${esc(description)}" />
    <meta name="twitter:image" content="${image}" />
    <meta http-equiv="refresh" content="0; url=${target}" />
    <link rel="canonical" href="${SITE_URL}/" />
  </head>
  <body>
    <p><a href="${target}">Play Spot the fake green</a></p>
    <script>location.replace(${JSON.stringify(target)});</script>
  </body>
</html>
`;
}

function hardSharePage(n: number, total: number, hardScores: { remand: number; coin: number }): string {
  const fmt = (x: number) => String(Math.round(x * 10) / 10);
  const title = `I scored ${n}/${total} on hard mode of Spot the fake green`;
  const description = `Real PRs where only hidden tests reveal the bug. Remand scored ${fmt(hardScores.remand)}/${total}; a coin scores ${fmt(hardScores.coin)}/${total}. Can you beat a coin?`;
  const image = `${SITE_URL}/og/hard-score-${n}.png`;
  const target = `/?h=${n}#/hard`;
  return sharePage(n, total, 0, 0)
    .replace(/<title>.*<\/title>/, `<title>${esc(title)}</title>`)
    .replace(/(<meta name="description" content=")[^"]*"/, `$1${esc(description)}"`)
    .replace(/(og:url" content=")[^"]*"/, `$1${SITE_URL}/h/${n}"`)
    .replace(/(og:title" content=")[^"]*"/, `$1${esc(title)}"`)
    .replace(/(og:description" content=")[^"]*"/, `$1${esc(description)}"`)
    .replace(/(og:image" content=")[^"]*"/, `$1${image}"`)
    .replace(/(og:image:alt" content=")[^"]*"/, `$1${esc(`Hard mode score card: you ${n} out of ${total}, Remand ${fmt(hardScores.remand)}, a coin ${fmt(hardScores.coin)}`)}"`)
    .replace(/(twitter:title" content=")[^"]*"/, `$1${esc(title)}"`)
    .replace(/(twitter:description" content=")[^"]*"/, `$1${esc(description)}"`)
    .replace(/(twitter:image" content=")[^"]*"/, `$1${image}"`)
    .replace(/url=\/\?s=\d+/, `url=${target}`)
    .replace(/location\.replace\("[^"]*"\)/, `location.replace(${JSON.stringify(target)})`)
    .replace(/<a href="[^"]*">Play Spot the fake green<\/a>/, `<a href="${target}">Play hard mode</a>`);
}

function sharePages(): Plugin {
  return {
    name: "remand-share-pages",
    apply: "build",
    generateBundle() {
      const game = JSON.parse(readFileSync(new URL("./public/traces/game.json", import.meta.url), "utf8"));
      const total: number = game.scores.rounds;
      const names = ["landing", ...Array.from({ length: total + 1 }, (_, n) => `score-${n}`)];
      for (const name of names) {
        const file = new URL(`${name}.png`, ogDir);
        if (!existsSync(file)) {
          if (!imagesOptional) this.error(`web/share/og/${name}.png is missing: run make share-images`);
          continue;
        }
        this.emitFile({ type: "asset", fileName: `og/${name}.png`, source: readFileSync(file) });
      }
      for (let n = 0; n <= total; n++) {
        this.emitFile({ type: "asset", fileName: `s/${n}.html`, source: sharePage(n, total, game.scores.remand, game.scores.grep_agent) });
      }
      const hard = JSON.parse(readFileSync(new URL("./public/traces/hard.json", import.meta.url), "utf8"));
      const hardTotal: number = hard.cards.length;
      for (let n = 0; n <= hardTotal; n++) {
        const file = new URL(`hard-score-${n}.png`, ogDir);
        if (!existsSync(file)) {
          if (!imagesOptional) this.error(`web/share/og/hard-score-${n}.png is missing: run make share-images`);
        } else {
          this.emitFile({ type: "asset", fileName: `og/hard-score-${n}.png`, source: readFileSync(file) });
        }
        this.emitFile({ type: "asset", fileName: `h/${n}.html`, source: hardSharePage(n, hardTotal, hard.scores) });
      }
    },
  };
}

export default defineConfig({
  define: { __PLAYBACK__: JSON.stringify(playback) },
  plugins: [react(), tailwindcss(), sharePages()],
  publicDir: "../data/public",
  server: {
    host: "127.0.0.1",
    port: 5173,
  },
});
