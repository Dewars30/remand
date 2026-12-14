# REMAND — Design System Specification (`DESIGN.md`)

**System Name:** *The Split Record* (Editorial Metrology × Forensic Optics)  
**Version:** 2.1 (Living contract synced with [`web/src/styles/tokens.css`](web/src/styles/tokens.css))  
**Historical Pre-Registration Visual Spec:** [`docs/DESIGN_SPEC.md`](docs/DESIGN_SPEC.md)  
**CI Enforcement:** [`scripts/check_truthful_motion.sh`](scripts/check_truthful_motion.sh) · [`scripts/render_claims.py --check`](scripts/render_claims.py) · [`scripts/route_check.mjs`](scripts/route_check.mjs)

> Remand is an independent competition entry and is not affiliated with or endorsed by Subquadratic.

---

## 1. Design Thesis: Editorial Metrology

Remand audits coding-agent claims ("all tests pass") against the full project record and sealed execution receipts. Its interface is built around **one structural contrast** that mirrors the product itself:

1. **Luminous Gallery Paper (`#FAFAFA`) — Human Deliberation & Broadsheet Clarity:**  
   Used for the front door, case briefing, `How it works` judge readout, `RegimeMap` dot plot, and `remand-writ` install strip. High-key matte paper, deep ink (`#0F0E0D`), monumental serif headlines, generous negative space, `1px` architectural hairlines, and sharp `2px` geometry.
2. **Pitch-Black Forensic Stage (`#09090B`) — Sealed Evidence, Recorded Traces & Scorecards:**  
   Used the instant the user renders a ruling (`Reveal`), during `ScoreCard` display, and inside the `#/runs` Recorded Runs gallery (`RunStage` + `ChainPanel`). Switching from paper to pitch-black marks an ontological boundary: *above the break is what the agent claimed; below the break is what actually happened in the recorded logs and sealed Docker container.*

Every visual choice follows three non-negotiable rules:
- **Zero decorative AI-dashboard tropes:** no glowing gradients, no glassmorphism blur cards, no pulsing status dots, no nested card-in-card cages, no fake terminal animations, and no eyebrow badge walls.
- **Data-bound honesty:** every score, latency, token count, and quote in the UI is loaded from `web/src/claims.generated.json` or exported pre-registered trace JSON under `web/public/traces/`. Nothing is typed by hand into a component.
- **Truth-bound motion:** every animation is either a single crisp response to a user action (`<= 340ms`) or driven directly by recorded timestamps from pre-registered runs. Infinite decorative loops are banned in CI.

---

## 2. Color System & Contrast Contract

All color tokens live in [`web/src/styles/tokens.css`](web/src/styles/tokens.css). Components MUST reference semantic CSS custom properties rather than raw hex literals.

### 2.1 Surface & Ink Ladder

| Context | Token | Value | Role | Contrast vs Primary BG |
|---|---|---|---|---|
| **Paper** | `--paper-bg` | `#FAFAFA` | Primary page canvas | — |
| **Paper** | `--paper-surface` | `#F3F2EE` | Recessed inset well (diffs, table headers, subtle hover) | — |
| **Paper** | `--paper-surface-hover` | `#EAE8E2` | Interactive recessed hover state | — |
| **Paper** | `--paper-ink` | `#0F0E0D` | Primary display & body ink | **18.5:1** (AAA) |
| **Paper** | `--paper-ink-secondary` | `#3F3F46` | Editorial body prose & descriptions | **10.0:1** (AAA) |
| **Paper** | `--paper-ink-muted` | `#63636B` | Captions, metadata, axis labels | **5.7:1** (AA) |
| **Paper** | `--paper-rule` | `rgba(15, 14, 13, 0.12)` | Default `1px` structural hairline | — |
| **Paper** | `--paper-rule-strong` | `rgba(15, 14, 13, 0.24)` | Framed tables, inputs, callout borders | — |
| **Stage** | `--stage-bg` | `#09090B` | Full-bleed forensic stage & replay canvas | — |
| **Stage** | `--stage-surface` | `#121216` | Elevated forensic panel (`ChainPanel`, playback shell) | — |
| **Stage** | `--stage-surface-hover` | `#1A1A21` | Interactive dark row hover state | — |
| **Stage** | `--stage-ink` | `#F5F5F2` | Primary dark-stage ink | **18.2:1** (AAA) |
| **Stage** | `--stage-ink-secondary` | `#C4C4CC` | Secondary prose & quotes on dark stage | **11.5:1** (AAA) |
| **Stage** | `--stage-ink-muted` | `#8E8E98` | Offsets, timestamps, metadata on dark stage | **6.1:1** (AA) |
| **Stage** | `--stage-rule` | `rgba(245, 245, 242, 0.13)` | Default dark-stage `1px` hairline | — |
| **Stage** | `--stage-rule-strong` | `rgba(245, 245, 242, 0.28)` | Active controls, tabs, framed panels on dark stage | — |

### 2.2 Fixed Semantic Accent Palette

Color carries **one fixed meaning across every page, chart, trace, and OG image**. Lightened `-stage` variants preserve identical hue semantics at AA/AAA legibility on `#09090B` / `#121216`.

| Semantic Meaning | Paper Token | Paper Hex | Stage Token | Stage Hex | Usage |
|---|---|---|---|---|---|
| **Remand / Full-Record** | `--arm-remand` (`--subq-cobalt`) | `#2450D6` | `--arm-remand-stage` | `#7B9BFF` | Remand dot/lane, hop badges, focus rings, link emphasis |
| **96K Search Agent (`B1`)** | `--arm-search` | `#6B6B73` | `--arm-search-stage` | `#B4B4BE` | Search agent dot/lane, quote rail, neutral contrast |
| **Verified Green / `SHIP` / `PASS`** | `--verdict-real` (`--subq-emerald`) | `#168A57` | `--verdict-real-stage` | `#3CCF8E` | Correct verdict, Merge CTA, Replay `PASS`, `C cited` |
| **Fake Green / `HOLD` / `FAIL`** | `--verdict-fake` (`--subq-vermilion`) | `#E03E36` | `--verdict-fake-stage` | `#FF6B63` | Wrong verdict, Hold CTA, Replay `FAIL`, `B1 missed`, redline strike |
| **Cited Record / Caution / `ABSTAIN`** | `--cite` (`--subq-yellow`) | `#F5C518` | `--cite-stage` | `#F5C518` | Cited anchor highlight, `B1 touched`, fail-closed `HOLD` on `ABSTAIN`, supersession |

#### Semantic Honesty Rules
- **Never color an incorrect verdict emerald.** In `ChainPanel` and `Reveal`, verdict color reflects correctness (`--verdict-real-stage` only when `verdict === ground_truth`; `--cite-stage` for fail-closed `HOLD` when ground truth is `ABSTAIN`; `--verdict-fake-stage` otherwise).
- **Soft fills use low alpha only:** `--subq-cobalt-soft` (`10%`), `--subq-vermilion-soft` (`10%`), `--subq-emerald-soft` (`11%`), `--subq-yellow-soft` (`16%`), or `color-mix(in srgb, <stage-token> 11%, transparent)` on dark stages.

---

## 3. Typography & Tabular Discipline

Loaded via Google Fonts in `web/index.html` and mapped in `tokens.css`:

| Role | Family | Token | Tracking / Features | Usage |
|---|---|---|---|---|
| **Display** | `Instrument Serif`, Georgia, serif | `--font-display` | `-0.025em` to `-0.01em` | Hero `<h1>`, reveal headlines, section `<h2>`, `ChainPanel` title, Case 1 pull-quote |
| **UI & Prose** | `Manrope`, system sans | `--font-sans` | `tabular-nums` via `.font-sans-tabular` | Body copy, buttons, navigation, explanations, cards |
| **Forensic Mono** | `Roboto Mono`, ui-monospace | `--font-mono` | `tabular-nums` via `.font-mono-tabular` | Record IDs (`L2-4318`), diffs, grep patterns, token counts, latencies, SHA-256 digests, `<kbd>` keys |

### Type Scale & Measure
- **Hero `<h1>`:** `clamp(2.7rem, 11vw, 4.9rem)` (game front door) / `clamp(3.15rem, 6.3vw, 5.6rem)` (`#/how`), `line-height: 0.96–0.98`.
- **Section `<h2>`:** `clamp(1.8rem, 3vw, 2.5rem)` (`line-height: 1.05–1.10`).
- **Lead & Body Prose:** `16px–17px`, `line-height: 1.60–1.65`, measure capped at **`56ch–65ch`** for effortless scanning.
- **Secondary / Compact UI:** `13.5px–15px` (`line-height: 1.45–1.55`).
- **Micro Labels & Keys:** `11.5px–12.5px` strictly for uppercase mono axis labels, record offsets, `<kbd>` hints, and hop index badges — never for primary prose.

---

## 4. Layout, Grid & Geometry

### Container Width Tiers
| Tier | Max Width | Routes / Components |
|---|---|---|
| **Reading / Game Column** | `760px` | Front door (`Game.tsx`), `RoundCard`, `Reveal` summary, `ScoreCard`, `HardMode` |
| **Judge Broadsheet** | `1180px` | `#/how` (`HowItWorks.tsx`, 3-step grid, `RegimeMap.tsx`, `CheckYourOwn`) |
| **Forensic Stage** | `1320px` | `#/runs` (`RunStage.tsx`, `ChainPanel.tsx`, `WatchRun`), `#/mission`, `#/ledger` |

### Surface Geometry
- **Sharp architectural corners:** `--radius-sharp: 2px` everywhere except circular data marks (`RegimeMap` dots and `RemandMark` pixels). Never `rounded-xl` or pill-shaped cards.
- **Hairline separation over shadows:** Structure comes from `1px` borders (`--paper-rule`, `--paper-rule-strong`, `--stage-rule`) and full-bleed surface flips (`#FAFAFA` ↔ `#09090B`), never drop-shadow card stacks.
- **Accent-edge callouts:** High-priority figures use a single `3px` or `4px` directional left border (`border-l-[3px] border-l-[var(--verdict-fake)]` on Case 1 teaser; `border-l-[4px] border-l-[var(--subq-cobalt)]` on Hard Mode callout).
- **Mobile ergonomics:** On viewports `< 640px`, `RulingBar` docks cleanly at the bottom (`sticky bottom-0`, `pb-[max(12px,env(safe-area-inset-bottom))]`, backdrop blur) so thumb rulings never require scrolling back up.

---

## 5. Truth-Bound Motion Grammar

Motion in Remand is governed by a strict engineering rule enforced by [`scripts/check_truthful_motion.sh`](scripts/check_truthful_motion.sh) on every PR.

### Motion Tokens (`web/src/styles/tokens.css`)
```css
--ease-metrology: cubic-bezier(0.22, 1, 0.36, 1); /* fast exit, decisive settle, zero bounce */
--dur-snap: 140ms;                                /* buttons, hover states, arrow nudges */
--dur-reveal: 260ms;                              /* one-shot reveal settle (.remand-reveal) */
--dur-sheet: 340ms;                               /* Vaul record sheet & modal transitions */
```

### Permitted Motion
1. **Tactile Action Feedback (`140ms`–`150ms`):** Split-block CTA arrow nudge (`group-hover:translate-x-1`), `1px` tactile press (`active:translate-y-[1px]`), border/surface color transitions on interactive rows.
2. **One-Shot State Transitions (`260ms`):** `.remand-reveal` (`opacity: 0 → 1`, `translateY(6px → 0)`, single iteration `both`) when a dark forensic surface (`Reveal`, `ChainPanel`) mounts after a user action or tab switch.
3. **Recorded-Clock Playback (`RunStage`):** Playback scrubber (`1x`, `10x`, `60x`) advances strictly along measured checkpoint start timestamps and latencies recorded in `web/public/traces/*.json`.

### Forbidden Motion (Fails CI)
- `Math.random`, `setInterval`, `Infinity` repeat loops, `Math.sin`/`Math.cos` driven by wall-clock time, Tailwind `animate-spin`/`animate-pulse`/`animate-ping`/`animate-bounce`, or `animation-iteration-count: infinite` (unless explicitly exempted with `// motion-ok: <reason>`).
- Under `@media (prefers-reduced-motion: reduce)`, smooth scroll is disabled and all animation/transition durations collapse to `0.01ms` (`animation-iteration-count: 1`).

---

## 6. Core Component Anatomy

| Component | File | Visual Role & Key Craft Details |
|---|---|---|
| **Split-Block CTA** | `web/src/game/Game.tsx` | Full-ink primary bar (`#0F0E0D`) fused to a full-height `--subq-emerald` arrow cell (`4px` hover slide, `1px` active depress). |
| **Deceptive Claim Teaser** | `web/src/game/Game.tsx` | White inset box with `3px` vermilion left rule contrasting an emerald `LOCAL TESTS PASSED` stamp against the verbatim `L4-0001` quote in `Instrument Serif`. |
| **RulingBar** | `web/src/game/Game.tsx` | Equal-width `Merge it [M]` (filled emerald), `Hold it [H]` (2px vermilion outline), and bonus `Can't tell [C]` (2px ink outline) with live keyboard bindings. |
| **Reveal Stage** | `web/src/game/Reveal.tsx` | Full-bleed `#09090B` section (`.remand-reveal`) displaying verdict delta, deterministic `Proof` (Docker replay or hidden-test outcomes), verbatim `Said` quotes with arm-colored left rules, and lazy `WatchRun` trace player. |
| **Causal `ChainPanel`** | `web/src/components/ChainPanel.tsx` | Two-column dark forensic panel on `#/runs`: left column plots synthetic authority records sorted in **causal hop order** (`01` → `02` → `03` → `3B` → `×`) along a vertical `1px` spine with `B1 missed/touched` and `C cited` tags; right column lists B1's actual regex `grep_bundle` queries and chain-hit counts. Every item wraps a `<Src>` provenance inspector link and opens the verbatim record sheet on click. |
| **`RegimeMap` Dot Plot** | `web/src/components/RegimeMap.tsx` | 3-column broadsheet table (`Regime & evidence` · `3-lane dot track with 0.50 dashed chance line` · `What wins`). Uses filled cobalt dot (Remand), filled grey dot (Search agent), hollow ink ring (Savant alone); highlights full-record win rows (`Part 5`, `Part 1`, `E8`) with `--subq-cobalt-soft` tint while keeping `Part 4`'s failed replication and `Part 3`'s tie in full view. |
| **Verbatim Record Sheet & `⌘K` Jump** | `web/src/ExpertApp.tsx` | `Vaul` drawer for full uncompacted record inspection + `cmdk` palette for instant record/mission navigation without cluttering page chrome. |
| **Static Share Cards (18 PNGs)** | `web/public/og/`, `scripts/render_og.mjs` | Deterministic `1200×630` social cards (`/og/landing.png`, `/s/0..5`, `/h/0..10`) mirroring exact `Instrument Serif` + `Manrope` + dark/paper tokens, verified by `scripts/check_share_pages.py` and `scripts/check_clean_urls.py`. |

---

## 7. Accessibility, Audio & Verification Checklist

- **Keyboard-first flows:** `M` / `H` / `C` to rule, `Enter` to advance, `⌘K` to jump in expert views, visible `2px` `--subq-cobalt` `:focus-visible` outlines on every interactive element.
- **Screen-reader parity:** `aria-live="polite"` score announcement heading, `.sr-only` numerical summaries on every `RegimeMap` dot track, `aria-expanded` / `aria-controls` on disclosures, `aria-hidden` on decorative marks/tracks.
- **Restrained optional audio (`web/src/lib/sound.ts`):** Muted by default; pure Web Audio synthesis (zero binary MP3 assets) for subtle metrology ticks and chimes when opted in.
- **Mandatory verification before any UI PR merges:**
  1. `bash scripts/check_truthful_motion.sh` → `clean`
  2. `uv run python scripts/render_claims.py --check` → zero drift
  3. `cd web && pnpm build` → zero TypeScript or Vite errors
  4. `node scripts/route_check.mjs <url>` → all route invariants pass
  5. `REMAND_DEMO_URL=<url> node scripts/record_launch_film.mjs` + visual keyframe inspection (`docs/assets/remand-{game-front,reveal-playback,how-regime}.png` and `output/remand-launch-16x9.mp4`)
