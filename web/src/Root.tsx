import { lazy, Suspense, useEffect, useState } from "react";

import type { ExpertView } from "./ExpertApp";
import { TOTAL } from "./game/data";
import { Game } from "./game/Game";

// Hash routes. The game is the front door; the expert pages load only when asked for.
const ExpertApp = lazy(() => import("./ExpertApp"));
const ScoreCard = lazy(() => import("./game/ScoreCard").then(m => ({ default: m.ScoreCard })));
const OgLanding = lazy(() => import("./game/OgLanding").then(m => ({ default: m.OgLanding })));

type Route =
  | { kind: "game" }
  | { kind: "expert"; view: ExpertView }
  | { kind: "og-score"; score: number }
  | { kind: "og-landing" };

function parse(hash: string): Route {
  const parts = hash.replace(/^#\/?/, "").split("/").filter(Boolean);
  switch (parts[0]) {
    case "how":
      return { kind: "expert", view: { view: "how" } };
    case "runs":
      return { kind: "expert", view: { view: "runs" } };
    case "ledger":
      return { kind: "expert", view: { view: "eval" } };
    case "mission":
      return { kind: "expert", view: { view: "mission", missionId: parts[1] } };
    case "og":
      if (parts[1] === "landing") return { kind: "og-landing" };
      if (parts[1] === "score") {
        const n = Number(parts[2]);
        if (Number.isInteger(n) && n >= 0 && n <= TOTAL) return { kind: "og-score", score: n };
      }
      return { kind: "game" };
    default:
      return { kind: "game" };
  }
}

function friendScore(): number | null {
  const raw = new URLSearchParams(window.location.search).get("s");
  if (raw === null) return null;
  const n = Number(raw);
  return Number.isInteger(n) && n >= 0 && n <= TOTAL ? n : null;
}

function Loading() {
  return (
    <p role="status" className="px-6 py-16 text-center text-[15px] text-[var(--paper-ink-muted)]">
      Loading…
    </p>
  );
}

export function Root() {
  const [route, setRoute] = useState<Route>(() => parse(window.location.hash));
  const [friend] = useState(friendScore);
  useEffect(() => {
    const onChange = () => setRoute(parse(window.location.hash));
    window.addEventListener("hashchange", onChange);
    window.addEventListener("popstate", onChange);
    return () => {
      window.removeEventListener("hashchange", onChange);
      window.removeEventListener("popstate", onChange);
    };
  }, []);
  useEffect(() => {
    document.title = route.kind === "expert" ? "Remand: how it works" : "Spot the fake green · Remand";
  }, [route.kind]);

  switch (route.kind) {
    case "game":
      return (
        <div className="min-h-screen bg-[var(--paper-bg)] text-[var(--paper-ink)]">
          <header className="mx-auto flex max-w-[760px] items-center justify-between px-5 pt-4 sm:px-8">
            <a href="#/" className="font-display text-[22px] leading-none">
              Remand
            </a>
            <a href="#/how" className="text-[14px] text-[var(--paper-ink-secondary)] underline-offset-4 hover:underline">
              How it works · for judges
            </a>
          </header>
          <main>
            <Game friend={friend} />
          </main>
        </div>
      );
    case "expert":
      return (
        <Suspense fallback={<Loading />}>
          <ExpertApp initialView={route.view} />
        </Suspense>
      );
    case "og-score":
      return (
        <Suspense fallback={null}>
          <div id="og">
            <ScoreCard you={route.score} variant="og" />
          </div>
        </Suspense>
      );
    case "og-landing":
      return (
        <Suspense fallback={null}>
          <div id="og">
            <OgLanding />
          </div>
        </Suspense>
      );
    default: {
      const never: never = route;
      return never;
    }
  }
}
