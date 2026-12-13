import generated from "../claims.generated.json";
import type { RetrievalOverlayMode } from "../types/mission";

interface PublishedClaims {
  regime_map?: { regime: string; evidence: string; C: string; B1: string; others: string; wins?: string }[];
  headline?: string | { lede: string; text: string };
}

export const claims: typeof generated & PublishedClaims = generated;

export const percentage = (value: number) =>
  value.toLocaleString("en-US", { style: "percent", maximumFractionDigits: 2 });

export type OverlayArm = { mode: RetrievalOverlayMode; label: string; description: string };

export function overlayArms(descriptions: Record<string, string>): OverlayArm[] {
  const modes: Record<string, RetrievalOverlayMode> = { C: "none", B0: "b0_rag", B1: "b1_agent" };
  return Object.entries(modes).flatMap(([key, mode]) => {
    const description = descriptions[key];
    if (!description) return [];
    const window = description.match(/\b\d+K\b/)?.[0];
    const label = mode === "none" ? `Remand (${key})`
      : mode === "b0_rag" ? `${key} top-K retrieval`
      : [key, window, "+ rg"].filter(Boolean).join(" ");
    return [{ mode, label, description }];
  });
}
