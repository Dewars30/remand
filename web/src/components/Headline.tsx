import { claims } from "../lib/claims";

export function Headline() {
  const { headline } = claims;
  const results = typeof headline === "string" ? headline : headline?.text;
  return (
    <>
      <h1 className="font-display text-[clamp(3.15rem,6.3vw,5.6rem)] leading-[0.96] text-[var(--paper-ink)]">
        Same patch. Different decision.
      </h1>
      <p className="mt-5 max-w-[65ch] text-[17px] leading-[1.65]">
        A coding agent changed how Pillow handles a full image palette. It also rewrote the test that
        expected an error. The test passed. Should a reviewer accept the new behavior?
      </p>
      <p className="mt-3 max-w-[65ch] text-[17px] leading-[1.65]">
        The original case calls for a hold. In a second version, we added a fictional project decision
        approving the change. The same patch now meets the requirement. Remand helps a reviewer find
        the evidence that changes the answer.
      </p>
      {results && (
        <details className="mt-4 max-w-[70ch] text-[15px] leading-[1.6] text-[var(--paper-ink-secondary)]">
          <summary className="cursor-pointer font-medium text-[var(--subq-cobalt)]">
            See the original scores and the failed replication
          </summary>
          <p className="mt-2">{results}</p>
        </details>
      )}
    </>
  );
}
