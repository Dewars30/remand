// Public numbers rendered from data/public by scripts/render_claims.py (`make claims`).
// Never hardcode a score or measured value in a component; read it from here.
import generated from "../claims.generated.json";

export type ScoredArm = "A" | "B0" | "B1" | "C" | "D";

export const claims = generated;

/** "right/total" for one arm across published missions, e.g. "2/2". */
export function score(arm: ScoredArm): string {
  return claims.scores[arm].text;
}

/** Turns are 0-indexed; L3 record IDs are 1-indexed: turn 158 is L3-0159. */
export function turnRef(recordId: string): string {
  return `turn ${Number(recordId.split("-")[1]) - 1} (${recordId})`;
}

export const percentage = (value: number) =>
  value.toLocaleString("en-US", { style: "percent", maximumFractionDigits: 2 });
