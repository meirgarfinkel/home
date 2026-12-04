// SPDX-License-Identifier: AGPL-3.0-or-later
// The scrubber on touch screens (the owner's choice): no strip taking room from the photos, only a small oval
// handle with up and down marks, a little in from the screen's right edge (clear of the phone's back gesture). It shows while scrolling and fades
// soon after; dragging it moves through the timeline live, with the month beside the finger while dragging.
// Positions go through the same year shares as the full scrubber.
import { ChevronDown, ChevronUp } from "lucide-react";
import { type PointerEvent, useEffect, useMemo, useRef, useState } from "react";
import { isMonth, monthName } from "./format.ts";
import { type MonthCount, monthAt, offsetOf, type Row, totalHeight } from "./layout.ts";
import { fromBar, toBar, yearBounds } from "./Scrubber.tsx";
import "./fastscroll.css";

const HANDLE = 48; // the handle's height
const SHOW_FOR = 1500; // ms after the last scroll

type Props = {
  rows: Row[];
  months: MonthCount[];
  height: number;
  offset: number;
  viewport: number;
  atEnd: boolean;
  scrollTo: (offset: number) => void;
  name?: (key: string) => string; // a group's name while dragging (search's own groups have theirs)
};

export function FastScroll({ rows, months, height, offset, viewport, atEnd, scrollTo, name = monthName }: Props) {
  const total = totalHeight(rows) || 1;
  const area = useRef<HTMLDivElement>(null);
  const [drag, setDrag] = useState<{ y: number; month: string } | null>(null);
  const [shown, setShown] = useState(false);
  const first = useRef(true);

  // biome-ignore lint/correctness/useExhaustiveDependencies: a new scroll position is what shows the handle
  useEffect(() => {
    if (first.current) {
      first.current = false; // hidden until you scroll
      return;
    }
    setShown(true);
    const timer = setTimeout(() => setShown(false), SHOW_FOR);
    return () => clearTimeout(timer);
  }, [offset]);

  const years = useMemo(() => {
    const out: { year: string; start: number }[] = [];
    for (const { month } of months) {
      if (!isMonth(month)) continue; // (a search's "No date" at the end: no year of its own)
      const year = month.slice(0, 4);
      if (out.at(-1)?.year !== year) out.push({ year, start: offsetOf(rows, month) });
    }
    return out;
  }, [months, rows]);
  const starts = useMemo(() => years.map((y) => y.start), [years]);
  const track = Math.max(1, height - HANDLE);
  const bounds = useMemo(() => yearBounds(starts, total, track), [starts, total, track]);

  const current = atEnd ? (months.at(-1)?.month ?? "") : monthAt(rows, offset);
  const handleTop = drag ? drag.y : toBar(starts, total, bounds, Math.min(offset, total));

  const yOf = (clientY: number) => {
    const top = area.current?.getBoundingClientRect().top ?? 0;
    return Math.min(track, Math.max(0, clientY - top - HANDLE / 2));
  };
  const follow = (y: number) => {
    const at = fromBar(starts, total, bounds, y);
    setDrag({ y, month: monthAt(rows, at) });
    scrollTo(Math.max(0, at - viewport / 2));
  };
  const onDown = (e: PointerEvent) => {
    e.currentTarget.setPointerCapture?.(e.pointerId);
    follow(yOf(e.clientY));
  };
  const onMove = (e: PointerEvent) => {
    if (drag) follow(yOf(e.clientY));
  };
  const end = () => setDrag(null);

  return (
    <div ref={area} className="hp-fastscroll" style={{ height }}>
      {drag && (
        <span className="hp-fastscroll__month" style={{ top: drag.y + HANDLE / 2 }}>
          {name(drag.month)}
        </span>
      )}
      <div
        className={shown || drag ? "hp-fastscroll__handle is-shown" : "hp-fastscroll__handle"}
        style={{ top: handleTop, height: HANDLE }}
        role="slider"
        tabIndex={-1}
        aria-label="Jump to a date"
        aria-orientation="vertical"
        aria-valuemin={0}
        aria-valuemax={Math.max(0, months.length - 1)}
        aria-valuenow={Math.max(
          0,
          months.findIndex((m) => m.month === current),
        )}
        aria-valuetext={current ? name(current) : undefined}
        onPointerDown={onDown}
        onPointerMove={onMove}
        onPointerUp={end}
        onPointerCancel={end}
      >
        <ChevronUp />
        <ChevronDown />
      </div>
    </div>
  );
}
