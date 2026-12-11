// SPDX-License-Identifier: AGPL-3.0-or-later
// The timeline (PIX-2.1, the Balanced design): month headings with counts, square unstyled tiles, newest
// first. Only rows near the screen exist in the page (TanStack Virtual); their places are arithmetic.

import { useVirtualizer, type Virtualizer } from "@tanstack/react-virtual";
import { type RefObject, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import type { Me, MonthItems, TimelineData } from "../api.ts";
import { useTouch } from "../useTouch.ts";
import { primeOpen } from "../viewer/sources.ts";
import { FastScroll } from "./FastScroll.tsx";
import { isMonth, length, monthName, photos } from "./format.ts";
import { keepThumb } from "./keptThumbs.ts";
import { anchorAt, GAP, HEAD, rows as makeRows, offsetFor, type Row, revealOffset, tileSize } from "./layout.ts";
import { Scrubber } from "./Scrubber.tsx";
import type { Picked } from "./selection.tsx";
import { usePicking } from "./usePicking.ts";
import type { useTimeline } from "./useTimeline.ts";
import "./timeline.css";

/** An element's size, or the window's while it has none yet (before layout, and in tests). */
function sizeOf(el: HTMLElement) {
  return { width: el.clientWidth || window.innerWidth, height: el.clientHeight || window.innerHeight };
}

function observeSize(
  instance: Virtualizer<HTMLDivElement, Element>,
  cb: (rect: { width: number; height: number }) => void,
) {
  const el = instance.scrollElement;
  if (!el) return;
  const read = () => cb(sizeOf(el));
  read();
  const observer = new ResizeObserver(read);
  observer.observe(el);
  return () => observer.disconnect();
}

function useSize(ref: RefObject<HTMLElement | null>) {
  const [size, setSize] = useState({ width: window.innerWidth, height: window.innerHeight });
  useLayoutEffect(() => {
    const el = ref.current;
    if (!el) return;
    const read = () => setSize(sizeOf(el));
    read();
    const observer = new ResizeObserver(read);
    observer.observe(el);
    return () => observer.disconnect();
  }, [ref]);
  return size;
}

type Timeline = ReturnType<typeof useTimeline>;

type Opener = (place: { id: number; month: string }) => void;

/** A group's heading when the groups aren't months (search results): its title, or null for none. */
type Heading = (key: string) => string | null;

export function TimelineView({
  me,
  cols,
  timeline,
  onOpen,
  covered = false,
  reveal = null,
  heading,
}: {
  me: Me;
  cols: number;
  timeline: Timeline;
  onOpen?: Opener;
  covered?: boolean; // the viewer is over it: out of reach of keys, focus and screen readers
  reveal?: { id: number; month: string } | null; // the viewer closed on this photo: show it, and focus it
  heading?: Heading; // groups that aren't (all) months: their headings (the scrubber only when in date order)
}) {
  const { data, items, want } = timeline;
  if (!data) return null;
  return (
    <div className="hp-timeline-page" inert={covered}>
      {data.months.length === 0 ? (
        <EmptyState me={me} />
      ) : (
        <Grid data={data} cols={cols} items={items} want={want} onOpen={onOpen} reveal={reveal} heading={heading} />
      )}
    </div>
  );
}

function EmptyState({ me }: { me: Me }) {
  return (
    <section className="hp-card hp-empty">
      <h1>Your photos will appear here</h1>
      <p className="hp-muted">
        {me.kind === "owner"
          ? "Add the folders where your photos and videos are, with Add folder in Settings (☰ → Settings). HomePix only reads them."
          : "Add folders on the computer HomePix runs on."}
      </p>
    </section>
  );
}

type GridProps = {
  onOpen?: Opener;
  reveal: { id: number; month: string } | null;
  data: TimelineData;
  cols: number;
  items: (month: string) => MonthItems | undefined;
  want: (months: string[]) => void;
  heading?: Heading;
};

function Grid({ data, cols, items, want, onOpen, reveal, heading }: GridProps) {
  const scroller = useRef<HTMLDivElement>(null);
  const touch = useTouch();
  const { width, height } = useSize(scroller);
  const tile = tileSize(width, cols, GAP);
  const rows = useMemo(() => makeRows(data.months, cols, tile, GAP, HEAD), [data.months, cols, tile]);
  const counts = useMemo(() => new Map(data.months.map((m) => [m.month, m.count])), [data.months]);
  const virtualizer = useVirtualizer({
    count: rows.length,
    getScrollElement: () => scroller.current,
    estimateSize: (i) => rows[i]!.height,
    overscan: Math.ceil((1.5 * height) / (tile + GAP)),
    initialRect: { width, height },
    observeElementRect: observeSize,
    useFlushSync: false, // don't force a synchronous render inside every scroll event
  });

  // New rows (another size, window width, or counts while indexing): keep the same place in the same month.
  const lastOffset = useRef(0);
  const previous = useRef(rows);
  useLayoutEffect(() => {
    if (previous.current === rows) return;
    const anchor = anchorAt(previous.current, lastOffset.current);
    previous.current = rows;
    virtualizer.measure();
    if (lastOffset.current > 0) virtualizer.scrollToOffset(offsetFor(rows, anchor));
  }, [rows, virtualizer]);

  // The viewer closed on this photo (maybe far from the one it opened on): scroll just enough to show it, and
  // give its tile the focus (without the browser scrolling again).
  // biome-ignore lint/correctness/useExhaustiveDependencies: only when a new place to show comes
  useLayoutEffect(() => {
    const el = scroller.current;
    if (!reveal || !el) return;
    const index = items(reveal.month)?.ids.indexOf(reveal.id) ?? -1;
    if (index < 0) return;
    const to = revealOffset(rows, reveal.month, index, el.scrollTop, el.clientHeight || height);
    if (to !== null) virtualizer.scrollToOffset(to);
    requestAnimationFrame(() =>
      el.querySelector<HTMLElement>(`.hp-tile[data-id="${reveal.id}"]`)?.focus({ preventScroll: true }),
    );
  }, [reveal]);

  const visible = virtualizer.getVirtualItems();
  // The months whose rows are on screen or near it, nearest first; fetched when this list changes.
  const nearKey = [...new Set(visible.map((v) => rows[v.index]!.month))].join(",");
  // biome-ignore lint/correctness/useExhaustiveDependencies: changed counts (a new months list) refetch near months
  useEffect(() => {
    if (nearKey) want(nearKey.split(","));
  }, [nearKey, want, data.months]);

  const picking = usePicking({ data, items, want, rows, cols, tile, gap: GAP, scroller, onOpen });

  const size =
    tile * (window.devicePixelRatio || 1) > data.thumbs.sizes[0]! ? data.thumbs.sizes.at(-1)! : data.thumbs.sizes[0]!;
  return (
    <div className={touch ? "hp-grid-frame is-touch" : "hp-grid-frame"}>
      <div
        ref={scroller}
        className="hp-grid"
        {...picking.sweep.handlers}
        onScroll={(e) => {
          lastOffset.current = e.currentTarget.scrollTop;
        }}
      >
        {picking.sweep.band}
        <div style={{ height: virtualizer.getTotalSize(), position: "relative" }}>
          {visible.map((v) => (
            <div key={v.key} className="hp-row" style={{ transform: `translateY(${v.start}px)`, height: v.size }}>
              <RowView
                row={rows[v.index]!}
                count={counts.get(rows[v.index]!.month) ?? 0}
                items={items}
                tile={tile}
                size={size}
                ext={data.thumbs.format}
                onOpen={onOpen}
                heading={heading}
                picking={picking}
              />
            </div>
          ))}
        </div>
      </div>
      {(!heading || isMonth(data.months[0]?.month ?? "")) && (
        <LiveScrubber
          name={heading ? (key) => heading(key) ?? monthName(key) : monthName}
          touch={touch}
          scroller={scroller}
          rows={rows}
          months={data.months}
          height={height}
          scrollTo={(o) => virtualizer.scrollToOffset(o)}
        />
      )}
    </div>
  );
}

/** The scrubber with its own copy of the scroll position, so scrolling re-renders only the scrubber. */
function LiveScrubber({
  name,
  touch,
  scroller,
  rows,
  months,
  height,
  scrollTo,
}: {
  name: (key: string) => string;
  touch: boolean;
  scroller: RefObject<HTMLDivElement | null>;
  rows: Row[];
  months: TimelineData["months"];
  height: number;
  scrollTo: (offset: number) => void;
}) {
  const [place, setPlace] = useState({ offset: 0, viewport: height, atEnd: false });
  useEffect(() => {
    const el = scroller.current;
    if (!el) return;
    let frame = 0;
    const read = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() =>
        setPlace({
          offset: el.scrollTop,
          viewport: el.clientHeight || height,
          // at the very bottom, the oldest month is "here" even if it's too short to reach the top
          atEnd: el.scrollTop > 0 && el.scrollTop >= el.scrollHeight - el.clientHeight - 1,
        }),
      );
    };
    read();
    el.addEventListener("scroll", read, { passive: true });
    return () => {
      el.removeEventListener("scroll", read);
      cancelAnimationFrame(frame);
    };
  }, [scroller, height]);
  const Shown = touch ? FastScroll : Scrubber;
  return <Shown rows={rows} months={months} height={height} {...place} scrollTo={scrollTo} name={name} />;
}

const KIND_NAME: Record<string, string> = { p: "Photo", v: "Video", l: "Live Photo" };

type RowProps = {
  onOpen?: Opener;
  row: Row;
  count: number;
  items: (month: string) => MonthItems | undefined;
  tile: number;
  size: number;
  ext: string;
  heading?: Heading;
  picking: ReturnType<typeof usePicking>;
};

function RowView({ row, count, items, tile, size, ext, onOpen, heading, picking }: RowProps) {
  if (row.kind === "head") {
    const title = heading ? heading(row.month) : monthName(row.month);
    return <MonthHead title={title} count={count} />;
  }
  const month = items(row.month);
  const cells = [];
  for (let i = row.first; i < row.first + row.count; i++) {
    const fp = month?.fingerprints[i];
    const id = month?.ids[i];
    const duration = id !== undefined ? month?.durations[String(id)] : undefined;
    const isPicked = id !== undefined && picking.picked.has(id);
    cells.push(
      <button
        type="button"
        key={i}
        data-id={id}
        data-tick-id={id}
        className={isPicked ? "hp-tile is-picked" : "hp-tile"}
        aria-pressed={picking.selecting ? isPicked : undefined}
        style={{ width: tile, height: tile }}
        onClick={(e) => id !== undefined && picking.click(e, id, row.month)}
        onPointerDown={(e) => {
          if (id === undefined) return;
          picking.touch.down(e, id, row.month);
          if (onOpen && fp && !picking.selecting)
            primeOpen({
              id,
              fingerprint: fp,
              kind: month?.kinds[i] ?? "p",
              shape: [month?.shapes?.[2 * i] ?? 4, month?.shapes?.[2 * i + 1] ?? 3],
            });
        }}
        onPointerMove={picking.touch.move}
        onPointerUp={picking.touch.up}
        onPointerCancel={picking.touch.cancel}
        onContextMenu={picking.touch.menu}
      >
        {fp && <Thumb src={`/thumbs/${fp}-${size}.${ext}`} alt={KIND_NAME[month?.kinds[i] ?? "p"]!} />}
        {duration !== undefined && <span className="hp-length">{length(duration)}</span>}
        {isPicked && (
          <span className="hp-tile-tick" aria-hidden>
            ✓
          </span>
        )}
      </button>,
    );
  }
  return <div className="hp-tiles">{cells}</div>;
}

function MonthHead({ title, count }: { title: string | null; count: number }) {
  return (
    <div className="hp-month">
      {title && <h2>{title}</h2>}
      <span className="hp-muted">{photos(count)}</span>
    </div>
  );
}

const RETRY_MS = 4000;

/** A thumbnail; until it's there (being made while indexing), the tile is a light grey box and it's asked
 * for again every few seconds. The alt text is for screen readers only, never drawn in the tile. */
function Thumb({ src, alt }: { src: string; alt: string }) {
  const [attempt, setAttempt] = useState(0);
  const [missing, setMissing] = useState(false);
  useEffect(() => {
    if (!missing) return;
    const timer = setTimeout(() => {
      setMissing(false);
      setAttempt((n) => n + 1);
    }, RETRY_MS);
    return () => clearTimeout(timer);
  }, [missing]);
  return (
    <img
      draggable={false}
      src={attempt ? `${src}?try=${attempt}` : src}
      alt={alt}
      decoding="async"
      fetchPriority="high"
      className={missing ? "is-missing" : undefined}
      onLoad={(e) => keepThumb(e.currentTarget.src)}
      onError={() => setMissing(true)}
    />
  );
}
