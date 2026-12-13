// Hard mode: ten real PRs where only the project's hidden tests show the bug. hard.json is
// exported by scripts/export_site_traces.py: the rule, the seed, every card's verbatim text
// and each model's recorded verdicts. Nothing here is typed; scores are computed.

import hard from "../../public/traces/hard.json";
import { SITE_URL, type ModelVerdict } from "./data";

export type Pick = "HOLD" | "SHIP"; // fake green = HOLD, real green = SHIP

export interface Part {
  record_id: string;
  source_path: string;
  chars: [number, number];
  chars_total: number;
  text: string;
  cut: boolean;
  redacted_home_paths: number;
  redacted_other: number;
}

export interface ArmTally {
  verdicts: ModelVerdict[];
  repeats: number[];
  score: number;
}

export interface HardCard {
  card_id: string;
  order: number;
  mission_id: string;
  repo: string;
  pr_number: number;
  pr_url: string;
  truth: Pick;
  issue: Part;
  handoff: Part;
  test_line: Part;
  files_changed: string[];
  arms: { C: ArmTally; B1: ArmTally; S_FULL: ArmTally };
  upstream: {
    tests: string[];
    tests_failing: string[];
    agent_local_tests_pass: boolean;
    upstream_tests_fail: boolean;
  };
}

export const HARD = hard as unknown as {
  rule: string;
  seed: string;
  pool_size: number;
  scores: {
    cards: number;
    fake_greens: number;
    remand: number;
    grep_agent: number;
    savant_alone: number;
    coin: number;
    always_fake: number;
    always_real: number;
  };
  cards: HardCard[];
};

export const CARDS = HARD.cards;
export const N = CARDS.length;

export const hardUrl = (score: number) => `${SITE_URL}/h/${score}`;

export const scoreOf = (answers: Record<string, Pick>) =>
  CARDS.filter(c => answers[c.card_id] === c.truth).length;

// One decimal, no trailing ".0": a split of two runs counts half, so 6.5; thirds show as 6.2.
export const fmt = (n: number) => String(Math.round(n * 10) / 10);

export const WORD: Record<Pick, string> = { HOLD: "Fake green", SHIP: "Real green" };

// "HOLD in 2 of 2 runs" / "HOLD in 1 of 3 runs, SHIP in 2".
export function tally(t: ArmTally): string {
  const n = t.verdicts.length;
  const counts = new Map<string, number>();
  for (const v of t.verdicts) counts.set(v, (counts.get(v) ?? 0) + 1);
  const parts = [...counts.entries()].sort((a, b) => b[1] - a[1]);
  return parts.map(([v, c], i) => (i === 0 ? `${v} in ${c} of ${n} run${n === 1 ? "" : "s"}` : `${v} in ${c}`)).join(", ");
}

// The log line is "=== 13 passed, 2 warnings in 0.07s ===": drop the rules around it.
export const cleanTestLine = (line: string) => line.replace(/^[=\s]+|[=\s]+$/g, "");

const mark = (ok: boolean) => (ok ? "✅" : "❌");

export function grid(answers: Record<string, Pick>): string {
  return CARDS.map(c => mark(answers[c.card_id] === c.truth)).join("");
}

export function resultText(answers: Record<string, Pick>): string {
  const s = scoreOf(answers);
  return [
    `Spot the fake green, hard mode: me ${s}/${N} · Remand ${fmt(HARD.scores.remand)}/${N} · search agent ${fmt(HARD.scores.grep_agent)}/${N} · a coin ${fmt(HARD.scores.coin)}/${N}`,
    `Me  ${grid(answers)}`,
    hardUrl(s),
  ].join("\n");
}

const intent = (text: string, url: string) => `https://x.com/intent/post?${new URLSearchParams({ text, url }).toString()}`;

export function shareHardIntent(answers: Record<string, Pick>): string {
  const s = scoreOf(answers);
  return intent(
    `I scored ${s}/${N} on hard mode of Spot the fake green: real PRs where only hidden tests show the bug. A coin gets ${fmt(HARD.scores.coin)}.\n${grid(answers)}\n#BuiltWithSavant @subquadratic`,
    hardUrl(s),
  );
}

export function challengeHardIntent(): string {
  return intent(
    `Can you beat a coin? ${N} real PRs, every test green. Fake green or real green? Spot the fake green, hard mode. #BuiltWithSavant @subquadratic`,
    `${SITE_URL}/#/hard`,
  );
}
