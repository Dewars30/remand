/**
 * Subquadratic-inspired sparse-pixel mosaic mark for REMAND.
 * Echoes the 4-color sparse attention matrix identity (Cobalt, Vermilion, Yellow, Emerald).
 */
interface SubqMarkProps {
  size?: number;
  className?: string;
}

const PIXELS: Array<{ x: number; y: number; color: string }> = [
  { x: 0, y: 0, color: "#E03E36" },
  { x: 2, y: 0, color: "#0F0E0D" },
  { x: 1, y: 1, color: "#2450D6" },
  { x: 3, y: 1, color: "#F5C518" },
  { x: 0, y: 2, color: "#168A57" },
  { x: 2, y: 2, color: "#2450D6" },
  { x: 1, y: 3, color: "#0F0E0D" },
  { x: 3, y: 3, color: "#E03E36" },
];

export function SubqMark({ size = 20, className }: SubqMarkProps) {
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
          fill={p.color}
        />
      ))}
    </svg>
  );
}
