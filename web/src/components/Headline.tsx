import gsap from "gsap";
import { SplitText } from "gsap/SplitText";
import { useEffect, useRef } from "react";
import { claims } from "../lib/claims";

gsap.registerPlugin(SplitText);

export function Headline() {
  const { headline } = claims;
  const text = typeof headline === "string" ? headline : headline?.text;
  const lede = typeof headline === "object" ? headline?.lede : undefined;
  const title = lede && text?.startsWith(lede) ? lede : text;
  const headlineRef = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    const el = headlineRef.current;
    if (!el) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

    const ctx = gsap.context(() => {
      const split = SplitText.create(el, { type: "words,lines", mask: "lines" });
      gsap.from(split.words, {
        yPercent: 105,
        opacity: 0,
        duration: 0.72,
        stagger: 0.045,
        ease: "power3.out",
        clearProps: "transform,opacity",
      });
    }, el);

    return () => ctx.revert();
  }, [title]);

  if (!title?.trim() || !text) return null;
  const rest = text.slice(title.length).trim();
  return (
    <>
      <h1 ref={headlineRef} className="font-display text-[clamp(3.15rem,6.3vw,5.6rem)] leading-[0.96] text-[var(--paper-ink)]">
        {title}
      </h1>
      {rest && <p className="mt-5 max-w-[65ch] text-[17px] leading-[1.65]">{rest}</p>}
    </>
  );
}
