import { existsSync, readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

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

export default defineConfig({
  define: { __PLAYBACK__: JSON.stringify(playback) },
  plugins: [react(), tailwindcss()],
  publicDir: "../data/public",
  server: {
    host: "127.0.0.1",
    port: 5173,
  },
});
