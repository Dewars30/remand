import type { EvalResultsV1, EvalResultsV2, EvalView } from "../types/mission";

export function toEvalView(raw: EvalResultsV1 | EvalResultsV2): EvalView {
  return {
    arms: "arms" in raw ? raw.arms : {},
    retired: "retired" in raw ? raw.retired : [],
    exploratoryNote: "Exploratory runs used one run per cell before pre-registration.",
  };
}
