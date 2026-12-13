// Arrow-key navigation for radio groups and tab lists (WAI-ARIA authoring practices):
// Left/Up and Right/Down move and select, Home/End jump to the ends.

export function rovingKeyDown<T>(
  e: React.KeyboardEvent,
  items: readonly T[],
  current: T,
  select: (next: T) => void,
): void {
  const i = items.indexOf(current);
  let next = -1;
  if (e.key === "ArrowRight" || e.key === "ArrowDown") next = (i + 1) % items.length;
  else if (e.key === "ArrowLeft" || e.key === "ArrowUp") next = (i - 1 + items.length) % items.length;
  else if (e.key === "Home") next = 0;
  else if (e.key === "End") next = items.length - 1;
  if (next < 0) return;
  e.preventDefault();
  select(items[next]);
  const group = e.currentTarget as HTMLElement;
  requestAnimationFrame(() => {
    const target = group.querySelectorAll<HTMLElement>("[role=radio],[role=tab]")[next];
    target?.focus();
  });
}
