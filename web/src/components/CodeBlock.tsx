import { useEffect, useState } from "react";

import { highlightCode } from "../lib/highlight";

interface CodeBlockProps {
  code: string;
  lang?: "diff" | "python" | "markdown";
  mode?: "light" | "dark";
  className?: string;
}

export function CodeBlock({
  code,
  lang = "diff",
  mode = "light",
  className = "",
}: CodeBlockProps) {
  const [html, setHtml] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    void highlightCode(code, lang, mode).then((rendered) => {
      if (alive) setHtml(rendered);
    });
    return () => {
      alive = false;
    };
  }, [code, lang, mode]);

  if (!html) {
    return (
      <pre
        className={`font-mono-tabular m-0 overflow-x-auto text-[13.5px] leading-[1.6] ${className}`}
      >
        <code>{code}</code>
      </pre>
    );
  }

  return (
    <div
      className={`remand-shiki ${className}`}
      // Shiki escapes all HTML entities from code strings before emitting span tags.
      dangerouslySetInnerHTML={{ __html: html }}
    />
  );
}
