// Normalizes data/public/eval_results.json (v1 or v2) into what the site renders.
// v2 keeps the v1 scorecard verbatim under `retired`; it is shown only as exploratory runs.

import type {
  EvalMissionV1,
  EvalResultsV1,
  EvalResultsV2,
  EvalView,
} from "../types/mission";

const EXPLORATORY_NOTE =
  "Exploratory runs: one run per cell, made before pre-registration, with prompts that changed between missions.";

function isV2(raw: EvalResultsV1 | EvalResultsV2): raw is EvalResultsV2 {
  return raw.schema_version.startsWith("2.");
}

export function toEvalView(raw: EvalResultsV1 | EvalResultsV2): EvalView {
  if (!isV2(raw)) {
    return {
      models: raw.models,
      exploratory: raw.missions,
      exploratoryNote: EXPLORATORY_NOTE,
      prereg: {},
      pooledAll: {},
      retiredIds: [],
    };
  }
  const scorecard = raw.retired.find((r) => r.retired_id.startsWith("eval_results_v1"));
  const exploratory =
    (scorecard?.payload.missions as Record<string, EvalMissionV1> | undefined) ?? {};
  return {
    models: raw.models,
    exploratory,
    exploratoryNote: EXPLORATORY_NOTE,
    prereg: raw.missions,
    pooledAll: raw.pooled.all ?? {},
    retiredIds: raw.retired
      .map((r) => r.retired_id)
      .filter((id) => !id.startsWith("eval_results_v")),
  };
}
