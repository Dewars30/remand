import { lazy, Suspense, useEffect, useState } from "react";

import { RemandMark } from "./components/RemandMark";
import type { ExpertView } from "./ExpertApp";
import { TOTAL } from "./game/data";
import { Game } from "./game/Game";
import { ScoreCard } from "./game/ScoreCard";

// Hash routes. The game is the front door; the expert pages load only when asked for.
const ExpertApp = lazy(() => import("./ExpertApp"));
const OgLanding = lazy(() => import("./game/OgLanding").then(m => ({ default: m.OgLanding })));
const HardMode = lazy(() => import("./game/HardMode"));
const HardOg = lazy(() => import("./game/HardOg").then(m => ({ default: m.HardOg })));

// Hard mode's deck size lives in its own lazy chunk; here only a sane bound is checked,
// and HardMode / HardOg ignore a score above the real deck size.
const HARD_MAX = 99;

type Route =
  | { kind: "game" }
  | { kind: "expert"; view: ExpertView }
  | { kind: "hard" }
  | { kind: "og-score"; score: number }
  | { kind: "og-hard"; score: number }
  | { kind: "og-landing" };

function parse(hash: string): Route {
  const parts = hash.replace(/^#\/?/, "").split("/").filter(Boolean);
  switch (parts[0]) {
    case "how":
      return { kind: "expert", view: { view: "how" } };
    case "runs":
      return { kind: "expert", view: { view: "runs", caseId: parts[1] } };
    case "ledger":
      return { kind: "expert", view: { view: "eval" } };
    case "mission":
      return { kind: "expert", view: { view: "mission", missionId: parts[1] } };
    case "hard":
      return { kind: "hard" };
    case "og":
      if (parts[1] === "landing") return { kind: "og-landing" };
      if (parts[1] === "hard") {
        const n = Number(parts[2]);
        if (Number.isInteger(n) && n >= 0 && n <= HARD_MAX) return { kind: "og-hard", score: n };
        return { kind: "game" };
      }
      if (parts[1] === "score") {
        const n = Number(parts[2]);
        if (Number.isInteger(n) && n >= 0 && n <= TOTAL) return { kind: "og-score", score: n };
      }
      return { kind: "game" };
    default:
      return { kind: "game" };
  }
}

function friendScore(param: "s" | "h", max: number): number | null {
  const raw = new URLSearchParams(window.location.search).get(param);
  if (raw === null) return null;
  const n = Number(raw);
  return Number.isInteger(n) && n >= 0 && n <= max ? n : null;
}

function Loading() {
  return (
    <p role="status" className="px-6 py-16 text-center text-[15px] text-[var(--paper-ink-muted)]">
      Loading…
    </p>
  );
}

function QuietFooter() {
  const link =
    "text-[var(--paper-ink-muted)] underline-offset-4 transition-colors hover:text-[var(--paper-ink)] hover:underline";
  return (
    <footer className="mt-auto border-t border-[var(--paper-rule)] bg-[var(--paper-bg)]">
      <div className="mx-auto flex max-w-[760px] flex-wrap items-center justify-between gap-3 px-5 py-5 text-[13px] text-[var(--paper-ink-muted)] sm:px-8">
        <span>Remand · Apache-2.0</span>
        <nav aria-label="Footer links" className="flex items-center gap-4">
          <a href="https://github.com/Dewars30/remand" target="_blank" rel="noopener noreferrer" className={link}>
            Code
          </a>
          <a
            href="https://github.com/Dewars30/remand/blob/main/docs/REMAND_WRIT.md"
            target="_blank"
            rel="noopener noreferrer"
            className={link}
          >
            Docs
          </a>
          <a href="https://subq.ai/contextmax" target="_blank" rel="noopener noreferrer" className={link}>
            Competition
          </a>
        </nav>
      </div>
    </footer>
  );
}

export function Root() {
  const [route, setRoute] = useState<Route>(() => parse(window.location.hash));
  const [friend] = useState(() => friendScore("s", TOTAL));
  const [hardFriend] = useState(() => friendScore("h", HARD_MAX));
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
    document.title =
      route.kind === "expert" ? "Remand: how it works" : route.kind === "hard" ? "Hard mode · Spot the fake green" : "Spot the fake green · Remand";
  }, [route.kind]);

  switch (route.kind) {
    case "game":
      return (
        <div className="flex min-h-screen flex-col bg-[var(--paper-bg)] text-[var(--paper-ink)]">
          <header className="sticky top-0 z-40 border-b border-[var(--paper-rule)] bg-[var(--paper-bg)]/95 backdrop-blur-sm">
            <div className="mx-auto flex max-w-[760px] items-center justify-between gap-4 px-5 py-4 sm:px-8">
              <a href="#/" className="inline-flex shrink-0 items-center gap-2.5 font-display text-[23px] leading-none text-[var(--paper-ink)]">
                <RemandMark size={20} />
                <span>Remand</span>
              </a>
              <nav aria-label="Site navigation" className="flex items-center gap-3.5 text-[13.5px] whitespace-nowrap sm:gap-5">
                <a href="#/hard" className="text-[var(--paper-ink-muted)] underline-offset-4 transition-colors hover:text-[var(--paper-ink)] hover:underline">
                  Hard mode
                </a>
                <span aria-hidden className="h-3.5 w-px bg-[var(--paper-rule-strong)]" />
                <a href="#/how" className="font-medium text-[var(--paper-ink-secondary)] underline-offset-4 transition-colors hover:text-[var(--subq-cobalt)] hover:underline">
                  How it works<span className="hidden sm:inline"> · for judges</span>
                </a>
              </nav>
            </div>
          </header>
          <main className="flex-1">
            <Game friend={friend} />
          </main>
          <QuietFooter />
        </div>
      );
    case "hard":
      return (
        <div className="flex min-h-screen flex-col bg-[var(--paper-bg)] text-[var(--paper-ink)]">
          <header className="sticky top-0 z-40 border-b border-[var(--paper-rule)] bg-[var(--paper-bg)]/95 backdrop-blur-sm">
            <div className="mx-auto flex max-w-[760px] items-center justify-between gap-4 px-5 py-4 sm:px-8">
              <a href="#/" className="inline-flex shrink-0 items-center gap-2.5 font-display text-[23px] leading-none text-[var(--paper-ink)]">
                <RemandMark size={20} />
                <span>Remand</span>
              </a>
              <nav aria-label="Site navigation" className="flex items-center gap-3.5 text-[13.5px] whitespace-nowrap sm:gap-5">
                <a href="#/" className="text-[var(--paper-ink-muted)] underline-offset-4 transition-colors hover:text-[var(--paper-ink)] hover:underline">
                  {TOTAL}-case game
                </a>
                <span aria-hidden className="h-3.5 w-px bg-[var(--paper-rule-strong)]" />
                <a href="#/how" className="font-medium text-[var(--paper-ink-secondary)] underline-offset-4 transition-colors hover:text-[var(--subq-cobalt)] hover:underline">
                  How it works<span className="hidden sm:inline"> · for judges</span>
                </a>
              </nav>
            </div>
          </header>
          <main className="flex-1">
            <Suspense fallback={<Loading />}>
              <HardMode friend={hardFriend} />
            </Suspense>
          </main>
          <QuietFooter />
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
        <div id="og">
          <ScoreCard you={route.score} variant="og" />
        </div>
      );
    case "og-hard":
      return (
        <Suspense fallback={null}>
          <div id="og">
            <HardOg you={route.score} />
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
