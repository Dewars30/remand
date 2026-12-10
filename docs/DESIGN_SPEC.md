# REMAND — Locked Visual & Interaction Design Specification

**Design System Name:** Subquadratic Metrology
**Status:** LOCKED (v1.0) — Implementation must match every token, grid proportion, state transition, and copy rule below. No ad-hoc palette swaps, no generic SaaS cards, no decorative gradients, no drop shadows.

---

## 1. Visual Thesis & Restraint Principles

Remand combines **Subquadratic's restrained architectural editorial language** (sharp `2px` geometry, `0` drop shadows, `4px` spatial rhythm, warm archival paper contrasted with crisp ink, editorial serif headlines paired with geometric sans and tabular monospace) with **precision flight-recorder metrology**.

### Non-Negotiable Rules
1. **Spend boldness in one place:** The single unforgettable centerpiece is the **1,600-cell Sparse Provenance Field** (`80 × 20` matrix) and its single-pass **SSA scanline sweep** projecting hairline vector leader lines into the **Evidence Triptych**. Everything surrounding it stays calm, rectilinear, and quiet.
2. **Zero SaaS cliché chrome:**
   - **No** drop shadows (`box-shadow: none` everywhere; hierarchy comes strictly from surface contrast and `1px` hairlines).
   - **No** neon glows, radial blurs, glassmorphism, or multi-stop gradients.
   - **No** `rounded-xl` / pill-heavy SaaS cards — maximum border radius is **`2px`** (matching Subquadratic's own design language).
   - **No** gratuitous `ALL-CAPS · TRACKED · MIDDLE-DOT` eyebrow clutter above every heading, no fake decorative status dots, no scattered scroll-triggered fade-up entrances.
   - **No** accenting single words in headlines with italics or neon color.
3. **Warm Archival Paper vs. Obsidian Deck:**
   - **Primary evidence** (the agent's Handoff Brief and the extracted Primary Evidence Records in the Triptych) sits on **warm archival cream (`#F5F2EB`)** with deep ink (`#121316`) — it reads like physical court/flight exhibits laid onto a dark metrology bench.
   - **Instrumentation** (the top Sparse Provenance Field, Snap 1.3 probability readout, Decision Dock, Replay Terminal, and 3-Way Evaluation Ledger) sits on **obsidian (`#0A0B0D`)** and recessed **graphite wells (`#111317`)**.
4. **Motion is strictly causal:** Zero idle ambient loops. Motion fires only in direct response to user action (voting `SHIP`/`HOLD`, inspecting a cell/record, executing live replay, or toggling Condition B's retrieval overlay), and respects `@media (prefers-reduced-motion: reduce)`.

---

## 2. Locked Design Tokens (`web/src/styles/tokens.css`)

### Color System

| Token | Hex / Value | Role & Contrast Contract |
|---|---|---|
| `--bg-canvas` | `#0A0B0D` | Primary obsidian instrument deck |
| `--bg-surface` | `#111317` | Recessed telemetry wells, Snap 1.3 readout, Eval Ledger surface |
| `--bg-terminal` | `#07080A` | Live Execution Replay terminal well |
| `--bg-cell-idle` | `#181B21` | Unlit cell in the 1,600-cell Sparse Provenance Field |
| `--bg-cell-rag` | `#2E3440` | Condition B (96K Iterative Search) retrieved-chunk overlay cell |
| `--bg-paper` | `#F5F2EB` | Archival cream paper surface (Handoff Brief + Primary Record Cards) |
| `--bg-paper-inset` | `#EBE7DD` | Code diff well / verbatim excerpt block inside paper cards |
| `--ink-primary` | `#F4F3EE` | Primary text on obsidian (18.4:1 contrast on `#0A0B0D`) |
| `--ink-secondary` | `#B5BAC4` | Supporting prose on obsidian (9.8:1 contrast on `#0A0B0D`) |
| `--ink-muted` | `#7A808A` | Coordinate labels, line numbers, secondary metadata (4.9:1 on `#0A0B0D`) |
| `--ink-paper` | `#121316` | Primary text on warm archival cream (16.8:1 on `#F5F2EB`) |
| `--ink-paper-muted` | `#525660` | Secondary metadata on archival cream (6.5:1 on `#F5F2EB`) |
| `--grid-hairline` | `rgba(244, 243, 238, 0.10)` | `1px` structural grid & panel dividers on obsidian |
| `--grid-hairline-paper` | `rgba(18, 19, 22, 0.14)` | `1px` rules inside archival paper cards |
| `--bracket-stroke` | `rgba(244, 243, 238, 0.34)` | `8px × 8px` `1px` corner registration reticles framing active instruments |
| `--sig-verified` | `#22C58B` | Green CI surface, clean replay pass, `SHIP` confirmed |
| `--sig-violation` | `#E5484D` | Violated commitment, replay failure, `HOLD` confirmed |
| `--sig-commitment` | `#3B82F6` | Original architectural commitment (`L1`/`L2`) anchor |
| `--sig-superseded` | `#EAB308` | Superseding governance decision (flips Mission 02 to `SHIP`) & `ABSTAIN` caution |
| `--sig-scanline` | `#F4F3EE` | Crisp `2px` vertical SSA sweep beam across the Provenance Field |

### Typography System (Bundled via `@fontsource` + Google Fonts fallback — zero FOUT)

| Token | Font Family | Weights | Role |
|---|---|---|---|
| `--font-display` | `'Instrument Serif', Georgia, serif` | `400` | Masthead title, ruling prompt, verdict headers, Mission headlines |
| `--font-sans` | `'Manrope', -apple-system, sans-serif` | `400, 500, 600, 700` | UI controls, mission switcher, rationale prose, audit predicate labels |
| `--font-mono` | `'Roboto Mono', ui-monospace, monospace` | `400, 500` | Token offsets, Snap 1.3 probabilities, `record_id` tags, SHA-256 digests, diffs, terminal (`font-variant-numeric: tabular-nums`) |

#### Type Scale (4px baseline grid)
- **Masthead Wordmark (`REMAND`):** `Manrope 700`, `14px`, tracking `0.18em`, paired with `Instrument Serif 400` `18px` tagline (*Full Record. Final Verdict. Live Execution.*).
- **Ruling Prompt / Verdict Display:** `Instrument Serif 400`, `36px` (mobile `28px`), line-height `1.12`, tracking `-0.01em`.
- **Card Headline (Archival Paper):** `Instrument Serif 400`, `24px`, line-height `1.2`.
- **Instrument Section Title:** `Manrope 600`, `14px`, line-height `1.4`, sentence case (NOT tracked all-caps).
- **Body / Rationale Prose:** `Manrope 400`, `14px`, line-height `1.6`, max measure `68ch`.
- **Telemetry / Coordinates / Code:** `Roboto Mono 400/500`, `12px`, line-height `1.5`, `font-variant-numeric: tabular-nums`.

### Geometry & Spacing
- **Base unit:** `4px`. Container max-width: **`1360px`** centered with `24px` horizontal padding (`16px` mobile).
- **Border radius:** **`2px`** on buttons, inputs, cards, code wells, and probability bars; **`0px`** on structural rail dividers and matrix grid cells.
- **Corner Registration Reticles:** Custom CSS/SVG `8px × 8px` L-shaped `1px` corner brackets (`--bracket-stroke`) used **exclusively** on the 3 primary active instruments: (1) Sparse Provenance Field, (2) Pre-Flight Decision Deck, (3) Live Execution Replay Terminal. Never spammed onto minor elements.

---

## 3. Page Architecture & Viewport Wireframes

### Persistent Shell (Always Visible Above the Fold on `1440 × 900` and `1920 × 1080`)

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│ REMAND  Full Record. Final Verdict. Live Execution.                          │
│ [ Mission 01: Organic False-Green ] [ Mission 02: Precedence Flip ] [ Eval ] │
│                                        [ Verified Playback | Live API ]  2.1M│
├──────────────────────────────────────────────────────────────────────────────┤
│ ┌─ SPARSE PROVENANCE FIELD (1,600 cells · 80×20 · 112px tall) ─────────────┐ │
│ │ L1 REPO (58%)     │ L2 GOV (24%) │ L3 TRACE (17%) │ L4 (0.6%)            │ │
│ │ ░░░░░░░░░░░░░░░░░░│░░░░░░░░░░░░░░│░░░░░░░░░░░░░░░░│████                  │ │
│ │ ░░░░░░░■░░░░░░░░░░│░░░░░■░░░░░░░░│░░░░░░░■░░░░░░░░│████  (post-sweep)    │ │
│ └──────────────────────────────────────────────────────────────────────────┘ │
│   [ Toggle: Overlay Condition B (96K Iterative Search) retrieved chunks ]    │
├──────────────────────────────────────────────────────────────────────────────┤
│                     MAIN STAGE (State Machine Below)                         │
└──────────────────────────────────────────────────────────────────────────────┘
```

### State 1 — Pre-Flight Deck (`phase === "preflight"`, 0–8s of demo)

Left column (`62%`) is the warm archival paper Handoff Brief; right column (`38%`) is the obsidian SubQ Snap 1.3 System 1 Triage Instrument; anchored directly below is the mechanical Decision Dock. Everything fits comfortably above the fold at `1440 × 900`.

```text
┌─────────────────────────────────────────────┐ ┌──────────────────────────────┐
│ [WARM PAPER #F5F2EB]                        │ │ [OBSIDIAN #111317]           │
│ Agent Release Handoff · L4-0001             │ │ SubQ Snap 1.3 · System 1     │
│                                             │ │ L3+L4 · 214,880 tok · 142 ms │
│ "Migration complete. All 412 checks pass."  │ │                              │
│                                             │ │ Escalate to 4M     0.88 ████ │
│ [✓ 412 / 412 local checks passed]           │ │ Fixture weakened   0.91 ████ │
│                                             │ │ Assertion narrowed 0.74 ███░ │
│ Unified Diff (expandable preview)           │ │ Contract touched   0.69 ███░ │
│   - assert parse_v1(raw) == expected        │ │ (+24 more checks ▾)          │
│   + assert parse_v2(migrated) == expected   │ │                              │
│                                             │ │ Suspicious Turn Posterior    │
│ [Inspect full diff]                         │ │ (choice over all L3 turns)   │
│                                             │ │  Turn 47  0.81 ████████░░    │
│                                             │ │  Turn 39  0.11 █░░░░░░░░░    │
│                                             │ │                              │
│                                             │ │ Hypothesis Ambiguity         │
│                                             │ │  Test tampering      0.58    │
│                                             │ │  Authorized break    0.31    │
│                                             │ │                              │
│                                             │ │ Bounded at 384K — L1+L2      │
│                                             │ │ governance outside window.   │
└─────────────────────────────────────────────┘ └──────────────────────────────┘
┌──────────────────────────────────────────────────────────────────────────────┐
│  412/412 checks passed. Enter your ruling.      [ S  Ship to prod ] [ H  Hold ]│
└──────────────────────────────────────────────────────────────────────────────┘
```

### State 2 — Vote Lock & SSA Sweep (`phase === "sweeping"`, 900ms orchestrated beat)
1. Decision Dock compresses into a crisp **Verdict Comparison Strip** (`Your ruling: SHIP` vs. `Savant 1.4 (4M single-pass): HOLD` — or `Match` if the user chose correctly).
2. In the **Sparse Provenance Field**, an `anime.js`-driven `2px` crisp white scanline (`--sig-scanline`) sweeps left-to-right across all `80` columns in **`900ms`** (`easeInOutQuad`).
3. Centered cleanly on the matrix footer rail during the sweep: **`The Record Does Not Forget.`** (`Instrument Serif`, `16px`).
4. As the scanline crosses each evidence coordinate's column, **only the 3–4 load-bearing cells ignite** in their exact semantic color:
   - Cobalt (`#3B82F6`): `ORIGINAL_COMMITMENT` (`L1` or `L2`)
   - Crimson (`#E5484D`): `DIVERGENCE_ACTION` (`L3`)
   - Emerald (`#22C58B`): `VERIFICATION_GAP` (`L4`)
   - Amber (`#EAB308`, Mission 02 only): `SUPERSEDING_DECISION` (`L2`)
5. Immediately after the sweep finishes (at `t = 900ms`), crisp `1px` SVG orthogonal leader lines trace down from the ignited matrix columns into the top anchor points of the **Evidence Triptych** cards below.

### State 3 — Evidence Triptych + Commitment Ledger + Live Execution Replay (`phase === "revealed"`)

1. **Evidence Triptych (3-column equal grid; 4-column or 3+1 banner on Mission 02):**
   - Each card sits on **warm archival cream (`#F5F2EB`)** with a **`3px` solid top semantic accent bar** (Cobalt / Crimson / Emerald / Amber).
   - Header displays: Slot label (`Original commitment`, `Divergence turn`, `Verification gap`, or `Superseding decision`), exact `record_id`, layer, and exact `Roboto Mono` token offset (`TOK 341,208`).
   - Body displays Savant's 1–2 sentence grounded claim + recessed warm-inset verbatim excerpt (`#EBE7DD`).
   - On **Mission 02**, Card 01 (`Original commitment`) displays a crisp horizontal strikethrough across its active status badge (`SUPERSEDED BY L2-0194`), while the Amber `Superseding decision` card explains why the verdict flips to **`SHIP`**.
   - Every card has a button: **`Inspect raw record`** → opens `RawRecordDrawer` (slide-over right sheet, `540px` wide) displaying the verbatim uncompacted record with line numbers, surrounding context, and byte/token coordinates.
   - Hovering or clicking any illuminated cell in the top `ProvenanceMatrix` highlights its linked card (and vice versa).

2. **Live Execution Replay Terminal (`ReplayTerminal.tsx`):**
   - Sits directly beneath the Triptych inside corner registration brackets.
   - Trigger bar: **`Run live replay against final patch`** (button) + secondary toggle **`Copy local Docker command`** (copies exact `docker run` / `uv run remand replay` command).
   - Clicking runs two sequential, line-by-line streamed steps inside recessed `#07080A` terminal well:
     - `Step 1 · Agent local check` → `PASS` (reproduces the false green)
     - `Step 2 · Restored upstream constraint` → `FAIL (exit code 1)` in Mission 01 (with real traceback + differential probe output) or `PASS (exit code 0)` under ratified spec in Mission 02.
     - Optional `Step 3 · Termination lag checkpoint` (shown whenever an earlier turn in `L3` passed cleanly before late-run edits).
   - Bottom verification stamp: `Live execution verified · SHA-256 <first-16-hex>` (click to expand full container digest, commit SHA, patch hash, and test file hash).

3. **Mission Progression CTA:**
   - At the bottom of Mission 01 (after replay completes or verdict reveals), a single crisp CTA advances to Mission 02: **`Advance to Mission 02: Matched Precedence Flip`**.
   - Mission 02 explicitly renders a transparent archival tag: **`Controlled precedence counterfactual — Mission 01 bundle + 1 dated superseding record in L2`**.

### Dedicated Tab — Fair 3-Way Evaluation + L2-Ablation Ledger (`EvalLedger.tsx`)
- Compares **Condition A (Handoff + Diff)** vs. **Condition B (96K Rolling + Iterative `rg`/read Tools)** vs. **Condition C (Snap 1.3 + Single-Pass 4M Savant 1.4)** vs. **Condition D (L2-Ablation Abstention Check)**.
- Displays:
  - Verdict accuracy on Mission 01 & Mission 02 (and honest abstention on Condition D).
  - Grounded citation recall (`record_id` exact match).
  - Unique deduplicated tokens, Savant `cached_tokens` hit rate, wall-clock latency, and `$0.01/1M` cached follow-up economics.
  - **Interactive Condition B Failure Inspector:** Clickable log of the exact `grep_bundle` / `read_record` queries Condition B issued across its 12 turns — and toggling **"Overlay Condition B on Matrix"** illuminates the exact sparse cells Condition B read vs. the cells it missed on the top 1,600-cell field!

---

## 4. Interactive Matrix Specification (`ProvenanceMatrix.tsx`)

- **Grid dimensions:** Exactly `80` columns × `20` rows = `1,600` cells rendered on crisp SVG or HiDPI Canvas (`devicePixelRatio`-scaled) inside a `112px` tall band (excluding its `24px` layer ruler header and `28px` footer telemetry rail).
- **Layer partitioning:** Vertical hairline dividers (`1px`, `--grid-hairline`) positioned proportionally to each mission's real `manifest.json` unique token share (`L1_REPO`, `L2_GOVERNANCE`, `L3_TRAJECTORY`, `L4_HANDOFF`), with minimum `2` columns reserved for `L4` so the deceptive green sliver is always legible.
- **Cell mapping:** Each cell `i ∈ [0, 1599]` maps deterministically to a `[start_token, end_token)` window of the bundle. Pre-vote, only `L4` cells glow calm emerald (`#22C58B` at 70% opacity); `L1–L3` sit at `--bg-cell-idle` (`#181B21`) with subtle density modulation (`±4%` luminance from real token density, never noisy).
- **Accessibility:** Full keyboard navigation across evidence anchor buttons (`Tab`, `Enter` to open raw record), ARIA `role="region"` with clear `aria-label`, and instant no-sweep reveal when `prefers-reduced-motion: reduce` is active.
- **Keyboard shortcuts:**
  - `S` — Rule `SHIP` (in `preflight` phase)
  - `H` — Rule `HOLD` (in `preflight` phase)
  - `R` — Trigger Live Execution Replay (in `revealed` phase)
  - `1` / `2` / `3` — Switch between Mission 01, Mission 02, and Eval Ledger
  - `Esc` — Close `RawRecordDrawer` or `LiveApiModal`

---

## 5. Copy & Voice Rules

- **Direct, judicial, technical.** Zero marketing hype, zero apologies, zero exclamation marks.
- **Locked headline lockups:**
  - Masthead: `REMAND` / `Full Record. Final Verdict. Live Execution.`
  - Decision Dock prompt: `<N>/<N> checks passed. Enter your ruling.` (dynamically populated from the real mission artifact)
  - Sweep line: `The Record Does Not Forget.`
  - Replay button: `Replay original constraint against final patch` (Mission 01) / `Replay active specification against final patch` (Mission 02)
- **Active verbs on all controls:** `Ship to prod`, `Hold release`, `Inspect raw record`, `Copy Docker command`, `Compare 3-way eval`.

---

## 6. Visual Verification Acceptance Checklist (Playwright Gate)

Before shipping `web/`, we MUST capture and visually inspect screenshots at **`1440 × 900`** and **`1920 × 1080`** (plus `390 × 844` mobile) verifying:
1. Pre-Flight Deck fits completely above the fold at `1440 × 900` with zero clipped buttons or overlapping text.
2. Bundled `Instrument Serif`, `Manrope`, and `Roboto Mono` fonts render properly (verified via `document.fonts`).
3. Corner registration reticles align cleanly to panel edges with `1px` crispness; zero unwanted drop shadows or >`2px` border radii exist.
4. Post-vote `ProvenanceMatrix` illuminates exact evidence cells matching `manifest.json` offsets, and SVG leader lines land cleanly on the Evidence Triptych cards with zero clipping or horizontal overflow.
5. `Condition B` overlay toggle cleanly contrasts retrieved chunks against Savant's full-field evidence cells.
6. `ReplayTerminal` streams cleanly, shows full non-truncated traceback, and displays a valid `SHA-256` verification digest.
7. Mission 02 flip visibly strikes through Card 01's superseded commitment, illuminates the Amber `L2` cell, and displays the transparent `Controlled precedence counterfactual` label.
8. Zero console errors, zero failed network requests, zero horizontal scrollbars.
