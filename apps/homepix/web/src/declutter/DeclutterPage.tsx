// SPDX-License-Identifier: AGPL-3.0-or-later
// Declutter (the declutter design): photos that may be junk, by kind, most likely first. They're selected as files
// are (useSweep: a tap, a shift-click range, a mouse drag's rectangle; nothing selected to start with; a double
// click or a long press opens one). While some are selected, Keep (they aren't listed again) and Move to Trash
// show at the right; Undo in ☰ takes either back. Thousands may be listed, so only the rows on screen are drawn,
// placed by arithmetic as the timeline's are (ADR 0008), and a tile draws again only when its own tick changes.
import { Button } from "@home/design";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { type Declutter, getDeclutter, keepClutter, type Picked, type TimelineData, trashClutter } from "../api.ts";
import { plural } from "../duplicates/DuplicatesPage.tsx";
import { Tick } from "../TickGrid.tsx";
import { rowAt, rows, tileSize, totalHeight } from "../timeline/layout.ts";
import { type Box, overlap, useSweep } from "../useSweep.tsx";
import "./declutter.css";

const HINT = "Select photos, then keep them or move them to the Trash.";
const MIN_TILE = 104; // px: tiles at least this wide, as many across as fit
const GAP = 8;
const HEAD = 44; // a section's heading
const AHEAD = 800; // px drawn beyond the screen, above and below

type Props = {
  version: number;
  thumbs: TimelineData["thumbs"];
  changed: (done: Promise<unknown>) => Promise<void>;
  onOpen: (id: number, key: string) => void;
};

export function DeclutterPage({ version, thumbs, changed, onOpen }: Props) {
  const [data, setData] = useState<Declutter | null>(null);
  const [failed, setFailed] = useState(false);
  const [ticked, setTicked] = useState<Set<number>>(new Set());
  const [unplugged, setUnplugged] = useState(0);
  const [view, setView] = useState({ width: 0, height: 0, top: 0 });
  const asked = useRef(0);
  const reload = useCallback(() => {
    const n = ++asked.current;
    getDeclutter()
      .then((d) => {
        if (n === asked.current) {
          setData(d);
          setFailed(false);
        }
      })
      .catch(() => n === asked.current && setFailed(true));
  }, []);
  useEffect(() => {
    void version;
    reload();
  }, [version, reload]);

  const sections = useMemo(() => (data ? data.sections.filter((s) => s.ids.length) : []), [data]);
  const order = useMemo(() => sections.flatMap((s) => s.ids), [sections]);
  const width = view.width || 1000; // (before it's measured)
  const cols = Math.max(2, Math.floor((width + GAP) / (MIN_TILE + GAP)));
  const tile = tileSize(width, cols, GAP);
  const layout = useMemo(
    () =>
      rows(
        sections.map((s) => ({ month: s.key, count: s.ids.length })),
        cols,
        tile,
        GAP,
        HEAD,
      ),
    [sections, cols, tile],
  );
  const byKey = useMemo(() => new Map(sections.map((s) => [s.key, s])), [sections]);
  const tilesIn = useCallback(
    (box: Box) => {
      const out: number[] = [];
      const pitch = tile + GAP;
      for (let k = rowAt(layout, Math.max(0, box.top)); k < layout.length; k++) {
        const row = layout[k]!;
        if (row.top > box.top + box.height) break;
        if (row.kind !== "tiles") continue;
        const ids = byKey.get(row.month)!.ids;
        for (let c = 0; c < row.count; c++) {
          if (overlap(box, { left: c * pitch, top: row.top, width: tile, height: tile })) out.push(ids[row.first + c]!);
        }
      }
      return out;
    },
    [layout, byKey, tile],
  );
  const sweep = useSweep(order, ticked, setTicked, undefined, tilesIn);
  const openOne = useCallback(
    (id: number) => {
      const s = sections.find((x) => x.ids.includes(id));
      if (s) onOpen(id, s.key);
    },
    [sections, onOpen],
  );

  // the area's size and scroll, for which rows to draw (once a frame at most)
  const area = sweep.area;
  const frame = useRef(0);
  const loaded = data !== null; // (the area is there once the list is)
  useEffect(() => {
    const el = area.current;
    if (!loaded || !el) return;
    const measure = () => {
      frame.current = 0;
      setView({ width: el.clientWidth, height: el.clientHeight, top: el.scrollTop });
    };
    const soon = () => {
      if (!frame.current) frame.current = requestAnimationFrame(measure);
    };
    measure();
    el.addEventListener("scroll", soon, { passive: true });
    const watch = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(soon);
    watch?.observe(el);
    return () => {
      el.removeEventListener("scroll", soon);
      watch?.disconnect();
      cancelAnimationFrame(frame.current);
    };
  }, [area, loaded]);

  if (failed && !data) return <p className="hp-people-note">HomePix isn't answering. Try again in a moment.</p>;
  if (!data) return <p className="hp-people-note">Looking for clutter…</p>;

  // the selected, in the page's order (and only those still listed)
  const picked = sections.flatMap((s) =>
    s.ids.flatMap((id, i) => (ticked.has(id) ? [[id, s.fingerprints[i]!] as const] : [])),
  );
  const n = picked.length;
  const act = (send: (p: Picked) => Promise<{ ok: boolean; unplugged?: number }>) => {
    const ids = picked.map(([id]) => id);
    const fingerprints = picked.map(([, fp]) => fp);
    const gone = new Set(ids);
    setTicked(new Set());
    setUnplugged(0);
    // (they leave the list at once; the page asks again once the change is done)
    setData(
      (d) =>
        d && {
          ...d,
          total: d.total - ids.length,
          sections: d.sections.map((s) => {
            const keep = s.ids.map((id) => !gone.has(id));
            return {
              ...s,
              ids: s.ids.filter((_, i) => keep[i]),
              fingerprints: s.fingerprints.filter((_, i) => keep[i]),
            };
          }),
        },
    );
    void changed(send({ ids, fingerprints }).then((r) => setUnplugged(r.unplugged ?? 0)));
  };
  // (the larger thumbnail on a sharper screen)
  const size = tile * (window.devicePixelRatio || 1) > thumbs.sizes[0]! ? thumbs.sizes.at(-1)! : thumbs.sizes[0]!;
  const height = view.height || window.innerHeight; // (before it's measured)
  const from = rowAt(layout, Math.max(0, view.top - AHEAD));
  const drawn = [];
  for (let k = from; k < layout.length && layout[k]!.top < view.top + height + AHEAD; k++) drawn.push(layout[k]!);
  return (
    <div className="hp-people">
      <div className="hp-clutter-act">
        <p className="hp-clutter-line">
          <span>{plural(data.total, "photo")}</span>
          {n === 0 && sections.length > 0 && (
            <>
              <span aria-hidden> · </span>
              <span>{HINT}</span>
            </>
          )}
        </p>
        {n > 0 && (
          <span className="hp-clutter-buttons">
            <Button onPress={() => act(keepClutter)}>{`Keep ${n}`}</Button>
            <Button variant="primary" onPress={() => act(trashClutter)}>
              {`Move ${n} to Trash`}
            </Button>
          </span>
        )}
      </div>
      {(data.unread > 0 || unplugged > 0 || data.problem) && (
        <div className="hp-clutter-notes">
          {data.unread > 0 && (
            <p className="hp-people-sub">{`Still reading ${plural(data.unread, "photo")} for search.`}</p>
          )}
          {unplugged > 0 && (
            <p className="hp-people-sub" role="status">
              {`${plural(unplugged, "photo")} ${unplugged === 1 ? "is" : "are"} on a drive that isn't plugged in.`}
            </p>
          )}
          {data.problem && <p className="hp-people-sub">{data.problem}</p>}
        </div>
      )}
      <div className="hp-people-scroll hp-sweep-area hp-clutter-scroll" ref={sweep.area} {...sweep.handlers}>
        {sweep.band}
        {!data.problem && sections.length === 0 && <p className="hp-people-note">Nothing here looks like clutter.</p>}
        <div className="hp-clutter-all" style={{ height: totalHeight(layout) }}>
          {drawn.map((row) => {
            const s = byKey.get(row.month)!;
            if (row.kind === "head")
              return (
                <h2 key={`h-${s.key}`} className="hp-clutter-title" style={{ top: row.top, height: HEAD }}>
                  {`${s.title} · ${s.ids.length}`}
                </h2>
              );
            return Array.from({ length: row.count }, (_, c) => {
              const i = row.first + c;
              const id = s.ids[i]!;
              return (
                <Tick
                  key={id}
                  id={id}
                  ticked={ticked.has(id)}
                  label={`${s.title}, photo ${i + 1}`}
                  onToggle={sweep.tap}
                  onOpen={openOne}
                  style={{ position: "absolute", left: c * (tile + GAP), top: row.top, width: tile, height: tile }}
                >
                  <img
                    className="hp-clutter-thumb"
                    src={`/thumbs/${s.fingerprints[i]}-${size}.${thumbs.format}`}
                    alt=""
                    loading="lazy"
                    decoding="async"
                    draggable={false}
                  />
                </Tick>
              );
            });
          })}
        </div>
      </div>
    </div>
  );
}
