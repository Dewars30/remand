import { claims } from "../lib/claims";

export function Headline() {
  const { headline } = claims;
  const text = typeof headline === "string" ? headline : headline?.text;
  const lede = typeof headline === "object" ? headline?.lede : undefined;
  const title = lede && text?.startsWith(lede) ? lede : text;
  if (!title?.trim() || !text) return null;
  const rest = text.slice(title.length).trim();
  return (
    <>
      <h1 className="font-display text-[clamp(3.15rem,6.3vw,5.6rem)] leading-[0.96] text-[var(--paper-ink)]">
        {title}
      </h1>
      {rest && <p className="mt-5 max-w-[65ch] text-[17px] leading-[1.65]">{rest}</p>}
    </>
  );
}
