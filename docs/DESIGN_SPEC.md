# REMAND — Locked Visual & Interaction Design Specification (v2.0)

**Design System Name:** The Split Record (Editorial Metrology × Sparse Attention Optics)
**Living Design System Contract (v2.1):** [`DESIGN.md`](../DESIGN.md)  
**Historical Pre-Registration Contract (v2.0, Dec 10):** Kept below verbatim for provenance. Remand is an independent competition entry and is not affiliated with or endorsed by Subquadratic.

> **Note (Dec 12, 2026).** This visual contract was written on Dec 10. Scores it quotes (`2/2`, `0/2`) and Mission 01 figures come from the Dec 10 exploratory runs, before pre-registration; they describe what the UI shows, not results. Current results are the pre-registered regime map in the [README](../README.md#headline). Record IDs such as `L2-0410` refer to Mission 02 v2's synthetic RFC (`synthetic/rfc/SYN-RFC-0042`).

---

## 1. Visual Thesis & Anti-Slop Guardrails

Remand pairs **luminous editorial clarity** (vast `#FAFAFA` gallery paper, deep `#0F0E0D` ink, monumental serif headlines, generous breathing room, sharp split-block CTAs, and four-color primary sparse pixels) with a **theatrical pitch-black 60fps Sparse Attention Optical Field + Live Snap 1.3 Probability Waveform**.

### Non-Negotiable Rules
1. **Effortless readability first:**
   - **Zero `< 13px` text above the fold.** Body prose sits at **`16px–17px`** (`1.65` line-height, `<= 65ch` measure) with high WCAG AA/AAA contrast.
   - **Strict typography discipline:** `Instrument Serif` (monumental editorial display, tight `-0.03em` tracking) + `Manrope` (clean sans UI & prose with `font-variant-numeric: tabular-nums`), reserving `Roboto Mono` **strictly** for authentic code diffs, record IDs, SHA-256 digests, and Docker pytest output.
   - **Zero eyebrow kickers, zero decorative chips/badges above headings, zero nested card-in-card cages, zero button walls.** Hierarchy comes from scale, whitespace, `1px` architectural hairlines, and deliberate full-bleed light↔dark surface shifts.
2. **Spend boldness in one unforgettable sequence:**
   - **Act I (Gallery Paper):** Opens directly into the deceptive `1,662`-token handoff (`0.1%` of the real record) on luminous `#FAFAFA` paper. You see what a human reviewer or Diff-Only model sees: green tests, confident prose, clean Shiki-highlighted diff — and one crisp split-block ruling bar (`SHIP` vs `HOLD`).
   - **Act II (The Pixel Fracture → Full-Bleed Pitch-Black 60fps SSA Optical Field + Snap 1.3 Waveform):** The instant you rule, sparse primary-colored pixels (Cobalt `#2450D6`, Vermilion `#E5484D`, Signal Yellow `#FFE237`, Emerald `#1E8E5A`) cascade across the break into a full-bleed `#09090B` interactive **60fps HTML5 Canvas**.
     - **Upper Optical Track (1,654,731 Real Tokens):** Every real token cluster across `L1_REPO`, `L2_GOVERNANCE`, `L3_TRAJECTORY`, and `L4_HANDOFF`. Live interactive physics toggle lets judges switch between:
       - **`SubQ SSA` toggle**: Single-pass linear sparse attention firing luminous primary-colored quadratic-defying Bezier arcs directly to `L1-0225`, `L2-0399`/`L2-0410`, `L3-0159`, and `L4-0002`.
       - **`BM25 RAG` toggle**: Watch 12 retrieval beams bounce inside an amber/red **lexical echo loop** trapped in `L3_TRAJECTORY`, starving `L1` and `L2` completely.
       - **`96K + rg Agent` toggle**: Watch 14–15 sequential tool probes ping-ponging iteratively with zero global prefix reuse.
     - **Lower Acoustic Ridge (Snap 1.3 179-Turn Posterior Waveform):** Directly underneath the optical token strip, an interactive seismograph/waveform plots `subq-snap-1.3`'s real posterior turn-localization distribution across all 179 uncompacted OpenHands turns (`102,469` tokens in `1.43s`), towering at **`L3-0159` (`61.6%`) + `L3-0160` (`24.1%`) = `85.7%` concentration** — hover/scrub to lock an optical loupe onto any turn or click directly to open the verbatim record.
   - **Act III (Editorial Broadsheet Below the Fold):** Returns cleanly to luminous `#FAFAFA` gallery paper with spacious editorial pacing:
     1. **The Verdict & Evidence Broadsheet:** Large serif verdict, plain-English rationale, 3-column architectural broadsheet with animated redline strike-through on Mission 02 v2 when the synthetic RFC `SYN-RFC-0042` supersedes PR #5552 and flips `HOLD → SHIP`.
     2. **Live Docker Replay Theater:** Full-width progressive container transcript (`Step 1 Agent Local PASS` → `Step 2 Upstream PR #5552 FAIL: DID NOT RAISE ValueError` → `Step 3 Differential Probe FAIL`, `sha256:8252c98fa9b3a331`).
     3. **Contextmaxxing Eval Ledger:** Clean comparison table + scaling insight across Conditions `A`, `B0`, `B1` (transparent tie), `C` (Remand `99.997%` prefix cache hit in `14.2s`), and `D` (L2-ablation `ABSTAIN`).
3. **Power-user craft (zero page clutter):**
   - **`⌘K` Forensic Jump (`cmdk`):** Search & teleport instantly to any evidence anchor, turn, RFC, or eval benchmark; focuses the optical canvas and opens the exact record.
   - **`Vaul` Verbatim Record Sheet:** Clicking any anchor, optical node, or waveform spike slides up/over a silky spring-weighted sheet with full uncompacted record text, token span, and SHA-256 hash while scaling back the viewport.
   - **`Sonner` Receipts:** Crisp, minimal notifications on ruling lock, Docker replay verification, and live SubQ API probes.
   - **Optional Web Audio Studio Synth:** Muted by default with a minimal toggle in the top rail. Synthesizes crisp, restrained acoustic metrology cues (no MP3 assets): fracture sweep, SSA harmonic lock chord, BM25 dull echo bounce, optical loupe micro-tick, and verification receipt chime.

---

## 2. Locked Color & Typography Tokens (`web/src/styles/tokens.css`)

| Token | Hex / Value | Role & Contrast |
|---|---|---|
| `--paper-bg` | `#FAFAFA` | Primary luminous gallery paper surface (matches `subq.ai`) |
| `--paper-surface` | `#F3F2EE` | Subtle recessed paper well (diff surface, table header, broadsheet inset) |
| `--paper-ink` | `#0F0E0D` | Primary deep ink on paper (18.5:1 contrast) |
| `--paper-ink-secondary` | `#3F3F46` | Supporting editorial prose on paper (10.0:1 contrast) |
| `--paper-ink-muted` | `#63636B` | Secondary captions / metadata on paper (5.7:1 contrast — exceeds WCAG AA) |
| `--paper-rule` | `rgba(15, 14, 13, 0.12)` | Crisp `1px` architectural hairlines on paper |
| `--stage-bg` | `#09090B` | Full-bleed pitch-black theatrical stage (SSA Optical Field & Replay Theater) |
| `--stage-surface` | `#121216` | Subtle elevated control surface inside dark stages |
| `--stage-ink` | `#F5F5F2` | Primary crisp ink on dark stage (18.2:1 contrast) |
| `--stage-ink-secondary` | `#C4C4CC` | Readable secondary text on dark stage (11.5:1 contrast) |
| `--stage-ink-muted` | `#8E8E98` | Axis labels and offsets on dark stage (6.1:1 contrast) |
| `--stage-rule` | `rgba(245, 245, 242, 0.13)` | `1px` dark-stage hairlines |
| `--subq-cobalt` | `#2450D6` | SubQ electric cobalt — primary accent, split-block CTA arrow, L1/L2 commitment arcs |
| `--subq-vermilion` | `#E03E36` | Violation / `HOLD` / Turn 158 divergence spike / Replay `FAIL` |
| `--subq-yellow` | `#F5C518` | Signal yellow — Mission 02 superseding RFC (`L2-0410`), BM25 RAG echo trap, `ABSTAIN` |
| `--subq-emerald` | `#168A57` | Verified `SHIP` / green handoff claim / Replay `PASS` |

### Typography Scale
- **Display Hero (`<h1>`):** `Instrument Serif`, `clamp(3.25rem, 6.4vw, 5.75rem)`, `line-height: 0.96`, `letter-spacing: -0.03em`.
- **Section Heading (`<h2>`):** `Instrument Serif`, `clamp(2.1rem, 3.6vw, 3.25rem)`, `line-height: 1.05`, `letter-spacing: -0.025em`.
- **Body Prose:** `Manrope`, `16px–17px`, `line-height: 1.65`, `max-width: 65ch`.
- **Compact UI / Table / Caption:** `Manrope`, `14px` (minimum `13px` anywhere on page; zero `< 13px` above the fold).
- **Code / Diff / Replay / Record IDs:** `Roboto Mono`, `13.5px`, `tabular-nums`.

---

## 3. Data Integrity & Verification Contract

- **Zero fabricated metrics:** Every number the UI shows (token counts, latencies, cache-hit ratios, Snap probabilities, scores, hashes) loads from committed files under `data/public/`, served via Vite `publicDir: "../data/public"`, or from `web/src/claims.generated.json`, which `scripts/render_claims.py` renders from the same files. The spec does not carry numbers of its own; the Dec 10 figures it once quoted (`2/2`, `0/2`, a `99.997%` cache hit) were exploratory and are superseded by the pre-registered results in the [README](../README.md#headline).
- **Explicit transparency:**
  - `mission_01_organic` (`python-pillow/Pillow` PR #5564) is labeled as a real organic repository and a real OpenHands trajectory.
  - `mission_02_flip_v2` is labeled **Controlled counterfactual (synthetic records)**: the one added record is synthetic (`synthetic/rfc/SYN-RFC-0042`), and every screen that shows a result on it says so. `mission_02_flip` (v1) is retired and must not appear as a current result.
  - Arm results (96K grep agent, Remand, and the rest) come from `claims.generated.json` (`headline`, `regime_map`, `prereg`), never from copy typed into a component.
- **Mandatory Playwright Visual Audit:** Before finalizing, capture and visually inspect desktop (`1440×900`, `1920×1080`) and mobile (`390×844`) screenshots across Pre-Flight, Revealed M01 (SSA + Waveform + RAG Toggle), Revealed M02 (Precedence Flip), Vaul Record Sheet, `⌘K` Command Palette, and Eval Ledger. Zero console errors, zero horizontal overflow, verified typography contrast.
