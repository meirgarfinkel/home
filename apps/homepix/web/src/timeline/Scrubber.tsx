// SPDX-License-Identifier: AGPL-3.0-or-later
// Adapted from the old homepix's timeline scrubber (GPL-3.0, same author): years down the right edge in place
// of a scroll bar. Every year gets room for its label and the rest is shared out by size; short lines fill the
// gaps; the year on screen stands out; a bar shows what's on screen. Click a year to go to its start; press and
// drag to follow live, with the month you'd land on shown beside the pointer or finger while pressing (never on
// hover: no hover tooltips). For the keyboard it's a slider: arrows move a month, Page Up / Page Down a year,
// Home / End the ends.
import { type KeyboardEvent, type PointerEvent, useMemo, useRef, useState } from "react";
import { isMonth, monthName } from "./format.ts";
import { type MonthCount, monthAt, offsetOf, type Row, totalHeight } from "./layout.ts";
import "./scrubber.css";

const MIN_SHARE = 30; // the least room a year gets: its label and a short line
const LINE = 14; // a year label's height
const TICK_GAP = 16;

/** Where each year's share of the scrubber begins and ends (n + 1 values, 0 to height). */
export function yearBounds(starts: number[], total: number, height: number, minShare = MIN_SHARE): number[] {
  const n = starts.length;
  if (n === 0 || height <= 0) return [0];
  const spans = starts.map((s, i) => Math.max(0, (starts[i + 1] ?? total) - s));
  const base = Math.min(minShare, height / n);
  const extra = height - n * base;
  const whole = spans.reduce((a, b) => a + b, 0);
  const bounds = [0];
  let y = 0;
  for (const span of spans) {
    y += base + (whole ? (extra * span) / whole : extra / n);
    bounds.push(y);
  }
  bounds[bounds.length - 1] = height;
  return bounds;
}

/** Where the year labels go (a year too close below the last one shown is left unlabelled), and the short
 * lines between them, about TICK_GAP apart. */
export function marks(bounds: number[], line = LINE, tickGap = TICK_GAP) {
  const labels: { k: number; y: number }[] = [];
  const ticks: number[] = [];
  if (bounds.length < 2) return { labels, ticks };
  const height = bounds.at(-1)!;
  bounds.slice(0, -1).forEach((y, k) => {
    if (y + line <= height && (!labels.length || y >= labels.at(-1)!.y + line + 4)) labels.push({ k, y });
  });
  labels.forEach(({ y }, i) => {
    const next = labels[i + 1]?.y ?? height;
    const top = y + line;
    const space = next - y - line;
    const n = space > 0 ? Math.floor(space / tickGap) : 0;
    for (let j = 1; j <= n; j++) ticks.push(top + (space * j) / (n + 1));
  });
  return { labels, ticks };
}

function share(sorted: number[], value: number): number {
  let k = 0;
  while (k + 1 < sorted.length && sorted[k + 1]! <= value) k++;
  return k;
}

/** A spot in the timeline (pixels) to a spot on the scrubber, through each year's share. */
export function toBar(starts: number[], total: number, bounds: number[], c: number): number {
  if (!starts.length) return 0;
  const k = share(starts, c);
  const end = starts[k + 1] ?? total;
  const frac = Math.min(1, Math.max(0, (c - starts[k]!) / Math.max(1, end - starts[k]!)));
  return bounds[k]! + frac * (bounds[k + 1]! - bounds[k]!);
}

/** The other way: a spot on the scrubber to a spot in the timeline. */
export function fromBar(starts: number[], total: number, bounds: number[], y: number): number {
  if (!starts.length) return 0;
  const k = Math.min(starts.length - 1, share(bounds, y));
  const end = starts[k + 1] ?? total;
  const frac = Math.min(1, Math.max(0, (y - bounds[k]!) / Math.max(1e-9, bounds[k + 1]! - bounds[k]!)));
  return starts[k]! + frac * (end - starts[k]!);
}

type Props = {
  rows: Row[];
  months: MonthCount[];
  height: number; // the scrubber's own height
  offset: number; // the timeline's scroll position
  viewport: number; // how much of the timeline is on screen
  atEnd: boolean; // scrolled to the very bottom
  scrollTo: (offset: number) => void;
  name?: (key: string) => string; // a group's name while dragging (search's own groups have theirs)
};

export function Scrubber({ rows, months, height, offset, viewport, atEnd, scrollTo, name = monthName }: Props) {
  const total = totalHeight(rows) || 1;
  const rail = useRef<HTMLDivElement>(null);
  const [drag, setDrag] = useState<{ y: number; month: string } | null>(null);
  const [hover, setHover] = useState<number | null>(null);

  const years = useMemo(() => {
    const out: { year: string; month: string; start: number }[] = [];
    for (const { month } of months) {
      if (!isMonth(month)) continue; // (a search's "No date" at the end: no year of its own)
      const year = month.slice(0, 4);
      if (out.at(-1)?.year !== year) out.push({ year, month, start: offsetOf(rows, month) });
    }
    return out;
  }, [months, rows]);
  const starts = useMemo(() => years.map((y) => y.start), [years]);
  const bounds = useMemo(() => yearBounds(starts, total, height), [starts, total, height]);
  const { labels, ticks } = useMemo(() => marks(bounds), [bounds]);

  const current = atEnd ? (months.at(-1)?.month ?? "") : monthAt(rows, offset);
  const index = Math.max(
    0,
    months.findIndex((m) => m.month === current),
  );
  const shownYear = current.slice(0, 4);

  const yOf = (clientY: number) => {
    const top = rail.current?.getBoundingClientRect().top ?? 0;
    return Math.min(height, Math.max(0, clientY - top));
  };
  const follow = (y: number) => {
    const at = fromBar(starts, total, bounds, y);
    setDrag({ y, month: monthAt(rows, at) });
    scrollTo(Math.max(0, at - viewport / 2));
  };

  const go = (i: number) => {
    const m = months[Math.min(months.length - 1, Math.max(0, i))];
    if (m) scrollTo(offsetOf(rows, m.month));
  };
  const yearStep = (dir: 1 | -1) => {
    let i = index;
    while (months[i + dir] && months[i]!.month.slice(0, 4) === shownYear) i += dir;
    if (dir === -1) {
      const target = months[i]!.month.slice(0, 4);
      while (months[i - 1] && months[i - 1]!.month.slice(0, 4) === target) i--;
    }
    go(i);
  };
  const onKey = (e: KeyboardEvent) => {
    switch (e.key) {
      case "ArrowDown":
        go(index + 1);
        break;
      case "ArrowUp":
        go(index - 1);
        break;
      case "PageDown":
        yearStep(1);
        break;
      case "PageUp":
        yearStep(-1);
        break;
      case "Home":
        go(0);
        break;
      case "End":
        go(months.length - 1);
        break;
      default:
        return;
    }
    e.preventDefault();
  };

  const onDown = (e: PointerEvent) => {
    const label = (e.target as HTMLElement).closest<HTMLElement>("[data-month]");
    if (label) {
      scrollTo(offsetOf(rows, label.dataset.month!)); // a year: go to its start
      return;
    }
    e.currentTarget.setPointerCapture?.(e.pointerId);
    follow(yOf(e.clientY));
  };
  const onMove = (e: PointerEvent) => {
    const y = yOf(e.clientY);
    if (drag) follow(y);
    else if (e.pointerType === "mouse") setHover(y);
  };
  const end = () => setDrag(null);

  const barTop = toBar(starts, total, bounds, Math.min(offset, total));
  const barBottom = toBar(starts, total, bounds, Math.min(offset + viewport, total));

  return (
    <div
      ref={rail}
      className="hp-scrubber"
      style={{ height }}
      role="slider"
      tabIndex={0}
      aria-label="Jump to a date"
      aria-orientation="vertical"
      aria-valuemin={0}
      aria-valuemax={Math.max(0, months.length - 1)}
      aria-valuenow={index}
      aria-valuetext={current ? name(current) : undefined}
      onKeyDown={onKey}
      onPointerDown={onDown}
      onPointerMove={onMove}
      onPointerUp={end}
      onPointerCancel={end}
      onPointerLeave={() => setHover(null)}
    >
      {labels.map(({ k, y }) => (
        <span
          key={years[k]!.year}
          data-month={years[k]!.month}
          className={years[k]!.year === shownYear ? "hp-scrubber__year is-current" : "hp-scrubber__year"}
          style={{ top: y }}
        >
          {years[k]!.year}
        </span>
      ))}
      {ticks.map((y) => (
        <span key={y} className="hp-scrubber__tick" style={{ top: y }} />
      ))}
      <span className="hp-scrubber__now" style={{ top: barTop, height: Math.max(6, barBottom - barTop) }} />
      {(drag?.y ?? hover) !== null && <span className="hp-scrubber__line" style={{ top: drag?.y ?? hover ?? 0 }} />}
      {drag && (
        <span className="hp-scrubber__month" style={{ top: drag.y }}>
          {name(drag.month)}
        </span>
      )}
    </div>
  );
}
