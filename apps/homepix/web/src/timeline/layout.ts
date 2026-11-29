// SPDX-License-Identifier: AGPL-3.0-or-later
// The timeline's layout as arithmetic (ADR 0008): every row's place comes from the months and their counts,
// so the grid never measures anything and the scrubber can reach any month at once.

export type MonthCount = { month: string; count: number };

export type Row =
  | { kind: "head"; month: string; top: number; height: number }
  | { kind: "tiles"; month: string; first: number; count: number; top: number; height: number };

/** Tiles across, from small to big. */
export const STEPS = [9, 7, 5, 4, 3, 2] as const;
export const GAP = 3;
export const HEAD = 52;

export function defaultCols(width: number): number {
  return width >= 900 ? 5 : 3;
}

export function tileSize(width: number, cols: number, gap: number): number {
  return (width - gap * (cols - 1)) / cols;
}

export function rows(months: MonthCount[], cols: number, tile: number, gap: number, head: number): Row[] {
  const out: Row[] = [];
  let top = 0;
  for (const { month, count } of months) {
    out.push({ kind: "head", month, top, height: head });
    top += head;
    for (let first = 0; first < count; first += cols) {
      const height = tile + gap;
      out.push({ kind: "tiles", month, first, count: Math.min(cols, count - first), top, height });
      top += height;
    }
  }
  return out;
}

/** The index of the row at an offset (binary search over the row tops). */
export function rowAt(r: Row[], offset: number): number {
  let lo = 0;
  let hi = r.length - 1;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (r[mid]!.top <= offset) lo = mid;
    else hi = mid - 1;
  }
  return lo;
}

export function monthAt(r: Row[], offset: number): string {
  return r.length ? r[rowAt(r, Math.max(0, offset))]!.month : "";
}

export function offsetOf(r: Row[], month: string): number {
  return r.find((x) => x.kind === "head" && x.month === month)?.top ?? 0;
}

export function totalHeight(r: Row[]): number {
  const last = r.at(-1);
  return last ? last.top + last.height : 0;
}

export type Anchor = { month: string; fraction: number };

/** The top and bottom of a month's rows. */
function monthSpan(r: Row[], month: string): [number, number] {
  const start = r.findIndex((x) => x.kind === "head" && x.month === month);
  if (start < 0) return [0, 0];
  let end = start + 1;
  while (end < r.length && r[end]!.month === month) end++;
  const last = r[end - 1]!;
  return [r[start]!.top, last.top + last.height];
}

/** Where an offset is, as a month and how far through it: survives the rows changing size. */
export function anchorAt(r: Row[], offset: number): Anchor {
  const month = monthAt(r, offset);
  const [top, bottom] = monthSpan(r, month);
  return { month, fraction: bottom > top ? Math.min(1, Math.max(0, (offset - top) / (bottom - top))) : 0 };
}

export function offsetFor(r: Row[], anchor: Anchor): number {
  const [top, bottom] = monthSpan(r, anchor.month);
  return top + anchor.fraction * (bottom - top);
}

/** Where to scroll so the item at `index` in `month` is on screen, moving as little as possible: null when it's
 * already there (or isn't in the timeline). Used when the viewer closes, to show the last photo seen. */
export function revealOffset(r: Row[], month: string, index: number, scrollTop: number, height: number): number | null {
  const row = r.find((x) => x.kind === "tiles" && x.month === month && x.first <= index && index < x.first + x.count);
  if (!row) return null;
  if (row.top >= scrollTop && row.top + row.height <= scrollTop + height) return null;
  return row.top < scrollTop ? row.top : row.top + row.height - height;
}
