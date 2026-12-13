interface RemandMarkProps {
  size?: number;
  tone?: "paper" | "stage";
  className?: string;
}

const PIXELS: Array<{ x: number; y: number; color: string; neutral?: boolean }> = [
  { x: 0, y: 0, color: "#E03E36" },
  { x: 2, y: 0, color: "#0F0E0D", neutral: true },
  { x: 1, y: 1, color: "#2450D6" },
  { x: 3, y: 1, color: "#F5C518" },
  { x: 0, y: 2, color: "#168A57" },
  { x: 2, y: 2, color: "#2450D6" },
  { x: 1, y: 3, color: "#0F0E0D", neutral: true },
  { x: 3, y: 3, color: "#E03E36" },
];

export function RemandMark({ size = 20, tone = "paper", className }: RemandMarkProps) {
  const neutralColor = tone === "stage" ? "#F5F5F2" : "#0F0E0D";
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 16 16"
      fill="none"
      aria-hidden="true"
      className={className}
    >
      {PIXELS.map((p) => (
        <rect
          key={`${p.x}-${p.y}`}
          x={p.x * 4}
          y={p.y * 4}
          width={3.4}
          height={3.4}
          rx={0.4}
          fill={p.neutral ? neutralColor : p.color}
        />
      ))}
    </svg>
  );
}
