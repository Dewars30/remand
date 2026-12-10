export function App() {
  return (
    <div className="min-h-screen bg-[var(--bg-canvas)] text-[var(--ink-primary)]">
      <header className="border-b border-[var(--grid-hairline)]">
        <div className="mx-auto flex max-w-[1360px] items-baseline justify-between px-6 py-4">
          <div className="flex items-baseline gap-4">
            <span className="text-[14px] font-bold tracking-[0.18em]">REMAND</span>
            <span className="font-display text-[18px] text-[var(--ink-secondary)]">
              Full Record. Final Verdict. Live Execution.
            </span>
          </div>
          <span className="font-mono-tabular text-[12px] text-[var(--ink-muted)]">
            SubQ Snap 1.3 + Savant 1.4
          </span>
        </div>
      </header>

      <main className="mx-auto max-w-[1360px] px-6 py-8">
        <section className="reticle-frame bg-[var(--bg-surface)] p-6">
          <h1 className="font-display text-[36px] leading-[1.12] tracking-[-0.01em]">
            The Record Does Not Forget.
          </h1>
          <p className="mt-3 max-w-[68ch] text-[var(--ink-secondary)]">
            Metrology deck scaffolded to{" "}
            <code className="font-mono-tabular text-[12px] text-[var(--ink-primary)]">
              docs/DESIGN_SPEC.md
            </code>
            . Awaiting verified Dec 10 Go/No-Go mission artifacts before wiring interactive
            instruments.
          </p>
        </section>
      </main>
    </div>
  );
}
