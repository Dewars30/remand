// Spot the fake green: data the game shows. game.json (rule, rounds, computed scores) and
// cases.json (traceable editorial copy) are small and bundled; each round's records,
// truth and verdict summaries load on demand from the exported trace files.

import copy from "./cases.json";
import game from "../../public/traces/game.json";

export type ModelVerdict = "SHIP" | "HOLD" | "ABSTAIN";
export type Ruling = "SHIP" | "HOLD" | "ABSTAIN";

export interface Field {
  text: string;
  source_record_ids: string[];
  source_files?: string[];
}

export interface Evidence {
  record_id: string;
  focus: string;
  gloss: string;
  source_record_ids: string[];
}

export interface CaseCopy {
  case_id: string;
  mission_id: string;
  title: string;
  project: string;
  constructed?: string;
  constructed_source_files?: string[];
  lead?: Evidence;
  task: Field;
  change_caption: Field;
  diff: { record_id: string; file: string; lines: string[]; source_record_ids: string[] };
  claim: { quotes: { record_id: string; quote: string }[]; source_record_ids: string[] };
  evidence: Evidence[];
  truth_explainer: Field;
}

export interface RoundSummary {
  case_id: string;
  round: number | null;
  scored: boolean;
  mission_id: string;
  ground_truth: ModelVerdict;
  file: string;
  remand: ModelVerdict | null;
  grep_agent: ModelVerdict | null;
}

export interface ArmSummary {
  verdict: ModelVerdict;
  confidence: number;
  correct: boolean;
  headline_finding: string;
  file: string;
}

export interface RecordExcerpt {
  record_id: string;
  layer: string;
  source_path: string;
  timestamp_or_turn: string;
  chars_total: number;
  windows: [number, number][];
  text: string[];
  redacted_home_paths: number;
  redacted_other: number;
}

export type Truth =
  | { kind: "replay"; steps: { step_id: string; label: string; command: string; status: string }[]; reproduce_command: string; source: { file: string } }
  | {
      kind: "upstream_tests";
      instance_id: string;
      upstream_dataset: string;
      upstream_tests: string[];
      upstream_tests_failing: string[];
      agent_local_tests_pass: boolean;
      upstream_tests_fail: boolean;
      source: { file: string };
    }
  | { kind: "controlled_record"; note: string; source: { file: string } }
  | { kind: "contradiction"; note: string; decisive_record_ids: string[]; inserted_source_paths: string[]; source: { file: string } };

export interface RoundData {
  case_id: string;
  round: number | null;
  mission_id: string;
  run_id: string;
  repeat: number;
  ground_truth: ModelVerdict;
  mission_label: string;
  arms: { C: ArmSummary | null; B1: ArmSummary | null };
  truth: Truth;
  records: Record<string, RecordExcerpt>;
  bundle_file: string;
}

export const GAME = game as {
  rule: string;
  repeat: number;
  rounds: RoundSummary[];
  scores: { rounds: number; remand: number; grep_agent: number; always_hold: number; always_merge: number };
  hard_mode_cards: number;
};

export const COPY: Record<string, CaseCopy> = Object.fromEntries(
  (copy.cases as CaseCopy[]).map(c => [c.case_id, c]),
);

export const SCORED = GAME.rounds.filter(r => r.scored);
export const BONUS = GAME.rounds.find(r => !r.scored);
export const TOTAL = SCORED.length;

const files = import.meta.glob<RoundData>("/public/traces/game__*.json", { import: "default" });

export function loadRound(r: RoundSummary): Promise<RoundData> {
  const loader = files[`/public/traces/${r.file}`];
  if (!loader) return Promise.reject(new Error(`Round file ${r.file} is missing`));
  return loader();
}

export const SITE_URL = "https://remand-theta.vercel.app";

// The model answers SHIP / HOLD / ABSTAIN; the game says Merge / Hold / Can't tell.
export const SAY: Record<Ruling, string> = { SHIP: "Merge", HOLD: "Hold", ABSTAIN: "Can't tell" };

export const isRight = (answer: Ruling | null | undefined, truth: ModelVerdict) => answer === truth;
