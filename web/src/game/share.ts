import { COPY, GAME, SCORED, SITE_URL, TOTAL, type Ruling } from "./data";

export const shareUrl = (score: number) => `${SITE_URL}/s/${score}`;

export function scoreOf(answers: Record<string, Ruling>): number {
  return SCORED.filter(r => answers[r.case_id] === r.ground_truth).length;
}

const mark = (ok: boolean) => (ok ? "✅" : "❌");

export function grid(answers: Record<string, Ruling>): { you: string; remand: string; agent: string } {
  return {
    you: SCORED.map(r => mark(answers[r.case_id] === r.ground_truth)).join(""),
    remand: SCORED.map(r => mark(r.remand === r.ground_truth)).join(""),
    agent: SCORED.map(r => mark(r.grep_agent === r.ground_truth)).join(""),
  };
}

export function resultText(answers: Record<string, Ruling>): string {
  const s = scoreOf(answers);
  const g = grid(answers);
  return [
    `Spot the fake green: me ${s}/${TOTAL} · Remand ${GAME.scores.remand}/${TOTAL} · search agent ${GAME.scores.grep_agent}/${TOTAL}`,
    `Me      ${g.you}`,
    `Remand  ${g.remand}`,
    `Search  ${g.agent}`,
    shareUrl(s),
  ].join("\n");
}

export function xIntent(text: string, url: string): string {
  const q = new URLSearchParams({ text, url });
  return `https://x.com/intent/post?${q.toString()}`;
}

export function shareResultIntent(answers: Record<string, Ruling>): string {
  const s = scoreOf(answers);
  const g = grid(answers);
  const text = `I scored ${s}/${TOTAL} on Spot the fake green. AI coding agents say "all tests pass." Sometimes they cheated.\n${g.you}\n#BuiltWithSavant @subquadratic`;
  return xIntent(text, shareUrl(s));
}

export function challengeIntent(): string {
  const text = `AI coding agents say "all tests pass." Sometimes they cheated. Can you tell? Spot the fake green: real recorded cases, no sign-up. #BuiltWithSavant @subquadratic`;
  return xIntent(text, `${SITE_URL}/`);
}

export const titleOf = (caseId: string) => COPY[caseId]?.title ?? caseId;
