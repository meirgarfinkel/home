// SPDX-License-Identifier: AGPL-3.0-or-later
// The timeline (PIX-2.1, the Balanced design): month headings with counts, square unstyled tiles, newest
// first. Only rows near the screen exist in the page (TanStack Virtual); their places are arithmetic.
import { ProgressLine } from "@home/design";
import { useVirtualizer, type Virtualizer } from "@tanstack/react-virtual";
import { type RefObject, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import type { IndexStatus, Me, MonthItems, TimelineData } from "../api.ts";
import { length, monthName, number, photos } from "./format.ts";
import { anchorAt, GAP, HEAD, rows as makeRows, offsetFor, type Row, tileSize } from "./layout.ts";
import { Scrubber } from "./Scrubber.tsx";
import { useTimeline } from "./useTimeline.ts";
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

export function TimelineView({ me, cols, added = 0 }: { me: Me; cols: number; added?: number }) {
  const { data, items, want, refresh } = useTimeline();
  useEffect(() => {
    if (added) refresh();
  }, [added, refresh]);
  if (!data) return null;
  return (
    <div className="hp-timeline-page">
      <StatusLines status={data.status} />
      {data.months.length === 0 ? <EmptyState me={me} /> : <Grid data={data} cols={cols} items={items} want={want} />}
    </div>
  );
}

function StatusLines({ status }: { status: IndexStatus }) {
  return (
    <div className="hp-status">
      {status.scanning && <ProgressLine label={`Looking through ${status.scanning}…`} />}
      {status.state === "error" && status.message && <p>{status.message}</p>}
      {status.state === "indexing" && status.total > 0 && (
        <ProgressLine
          label={`Indexing ${number(status.done)} of ${number(status.total)}`}
          value={status.done}
          maxValue={status.total}
        />
      )}
      {status.offline.map((o) => (
        <p key={o.label} className="hp-muted">
          {o.label} is unplugged: {photos(o.count)} offline
        </p>
      ))}
      {status.unreadable > 0 && (
        <p className="hp-muted">
          {number(status.unreadable)} {status.unreadable === 1 ? "file couldn't" : "files couldn't"} be read
        </p>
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
          ? "Add the folders where your photos and videos are, with Add folder above. homepix only reads them."
          : "Add folders on the computer homepix runs on."}
      </p>
    </section>
  );
}

type GridProps = {
  data: TimelineData;
  cols: number;
  items: (month: string) => MonthItems | undefined;
  want: (months: string[]) => void;
};

function Grid({ data, cols, items, want }: GridProps) {
  const scroller = useRef<HTMLDivElement>(null);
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

  const visible = virtualizer.getVirtualItems();
  // The months whose rows are on screen or near it, nearest first; fetched when this list changes.
  const nearKey = [...new Set(visible.map((v) => rows[v.index]!.month))].join(",");
  // biome-ignore lint/correctness/useExhaustiveDependencies: changed counts (a new months list) refetch near months
  useEffect(() => {
    if (nearKey) want(nearKey.split(","));
  }, [nearKey, want, data.months]);

  const size =
    tile * (window.devicePixelRatio || 1) > data.thumbs.sizes[0]! ? data.thumbs.sizes.at(-1)! : data.thumbs.sizes[0]!;
  return (
    <div className="hp-grid-frame">
      <div
        ref={scroller}
        className="hp-grid"
        onScroll={(e) => {
          lastOffset.current = e.currentTarget.scrollTop;
        }}
      >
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
              />
            </div>
          ))}
        </div>
      </div>
      <LiveScrubber
        scroller={scroller}
        rows={rows}
        months={data.months}
        height={height}
        scrollTo={(o) => virtualizer.scrollToOffset(o)}
      />
    </div>
  );
}

/** The scrubber with its own copy of the scroll position, so scrolling re-renders only the scrubber. */
function LiveScrubber({
  scroller,
  rows,
  months,
  height,
  scrollTo,
}: {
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
  return <Scrubber rows={rows} months={months} height={height} {...place} scrollTo={scrollTo} />;
}

const KIND_NAME: Record<string, string> = { p: "Photo", v: "Video", l: "Live Photo" };

type RowProps = {
  row: Row;
  count: number;
  items: (month: string) => MonthItems | undefined;
  tile: number;
  size: number;
  ext: string;
};

function RowView({ row, count, items, tile, size, ext }: RowProps) {
  if (row.kind === "head") return <MonthHead month={row.month} count={count} />;
  const month = items(row.month);
  const cells = [];
  for (let i = row.first; i < row.first + row.count; i++) {
    const fp = month?.fingerprints[i];
    const id = month?.ids[i];
    const duration = id !== undefined ? month?.durations[String(id)] : undefined;
    cells.push(
      <div key={i} className="hp-tile" style={{ width: tile, height: tile }}>
        {fp && (
          <img
            src={`/thumbs/${fp}-${size}.${ext}`}
            alt={KIND_NAME[month?.kinds[i] ?? "p"]}
            loading="lazy"
            decoding="async"
          />
        )}
        {duration !== undefined && <span className="hp-length">{length(duration)}</span>}
      </div>,
    );
  }
  return <div className="hp-tiles">{cells}</div>;
}

function MonthHead({ month, count }: { month: string; count: number }) {
  return (
    <div className="hp-month">
      <h2>{monthName(month)}</h2>
      <span className="hp-muted">{photos(count)}</span>
    </div>
  );
}
