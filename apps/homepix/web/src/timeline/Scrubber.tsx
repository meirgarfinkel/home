// SPDX-License-Identifier: AGPL-3.0-or-later
// The scrubber (PIX-2.1): years as visible text down the right edge, placed where each year starts in the
// timeline. Dragging shows the month under the pointer or finger; letting go jumps there. For the keyboard
// it's a slider: arrows move a month, Page Up / Page Down a year, Home / End the ends.
import { type KeyboardEvent, type PointerEvent, useMemo, useRef, useState } from "react";
import { monthName } from "./format.ts";
import { type MonthCount, monthAt, offsetOf, type Row, totalHeight } from "./layout.ts";
import "./scrubber.css";

const LABEL = 14; // px a year label needs; closer ones are skipped, never overlapped

type Props = {
  rows: Row[];
  months: MonthCount[];
  height: number;
  offset: number;
  scrollTo: (offset: number) => void;
};

export function Scrubber({ rows, months, height, offset, scrollTo }: Props) {
  const total = totalHeight(rows) || 1;
  const rail = useRef<HTMLDivElement>(null);
  const [drag, setDrag] = useState<{ y: number; month: string } | null>(null);

  const years = useMemo(() => {
    const out: { year: string; top: number }[] = [];
    let last = Number.NEGATIVE_INFINITY;
    for (const { month } of months) {
      const year = month.slice(0, 4);
      if (out.at(-1)?.year === year) continue;
      const top = (offsetOf(rows, month) / total) * height;
      if (top - last >= LABEL && top <= height - LABEL / 2) {
        out.push({ year, top });
        last = top;
      }
    }
    return out;
  }, [months, rows, total, height]);

  const current = monthAt(rows, offset);
  const index = Math.max(
    0,
    months.findIndex((m) => m.month === current),
  );

  const monthAtY = (clientY: number) => {
    const top = rail.current?.getBoundingClientRect().top ?? 0;
    const y = Math.min(height, Math.max(0, clientY - top));
    return { y, month: monthAt(rows, (y / height) * total) };
  };

  const go = (i: number) => {
    const m = months[Math.min(months.length - 1, Math.max(0, i))];
    if (m) scrollTo(offsetOf(rows, m.month));
  };

  const yearStep = (dir: 1 | -1) => {
    const year = current.slice(0, 4);
    let i = index;
    while (months[i + dir] && months[i]!.month.slice(0, 4) === year) i += dir;
    if (dir === -1) {
      // to the first (newest) month of that newer year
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
    e.currentTarget.setPointerCapture?.(e.pointerId);
    setDrag(monthAtY(e.clientY));
  };
  const onMove = (e: PointerEvent) => {
    if (drag) setDrag(monthAtY(e.clientY));
  };
  const onUp = (e: PointerEvent) => {
    if (!drag) return;
    const { month } = monthAtY(e.clientY);
    setDrag(null);
    scrollTo(offsetOf(rows, month));
  };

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
      aria-valuetext={current ? monthName(current) : undefined}
      onKeyDown={onKey}
      onPointerDown={onDown}
      onPointerMove={onMove}
      onPointerUp={onUp}
      onPointerCancel={() => setDrag(null)}
    >
      {years.map((y) => (
        <span key={y.year} className="hp-scrubber__year" style={{ top: y.top }}>
          {y.year}
        </span>
      ))}
      <span className="hp-scrubber__now" style={{ top: (Math.min(offset, total) / total) * height }} />
      {drag && (
        <span className="hp-scrubber__month" style={{ top: drag.y }}>
          {monthName(drag.month)}
        </span>
      )}
    </div>
  );
}
