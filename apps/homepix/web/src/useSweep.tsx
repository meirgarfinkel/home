// SPDX-License-Identifier: AGPL-3.0-or-later
// Selecting tiles as files are selected (the old homepix's): a tap selects or unselects one; a shift-click
// selects everything from the last one tapped to it; and with a mouse, a drag sweeps out a light blue rectangle,
// and every tile it touches is selected, or unselected when the drag began on a selected one. Dragging back puts
// them back as they were; past the top or bottom of the area it scrolls on. (On a phone a drag scrolls.)
import {
  type PointerEvent as ReactPointerEvent,
  type RefObject,
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";
import { toggled } from "./TickGrid.tsx";

const MOVE = 5; // px before a press becomes a drag
const SCROLL_EVERY = 30; // ms

type Point = { x: number; y: number };
/** A box in the area's content (scrolled) coordinates. */
export type Box = { left: number; top: number; width: number; height: number };
type Sweep = {
  from: Point; // in the area's content coordinates
  client: Point; // the pointer, on screen
  base: Set<number>; // what was selected before the press
  select: boolean;
  moved: boolean;
};

export function useSweep(
  order: number[],
  ticked: Set<number>,
  setTicked: (next: Set<number>) => void,
  areaRef?: RefObject<HTMLDivElement | null>, // (the area, when the page already holds it)
  tilesIn?: (box: Box) => number[], // the tiles a box touches, from the page's layout (else from what's drawn)
) {
  const own = useRef<HTMLDivElement>(null);
  const area = areaRef ?? own;
  const anchor = useRef<number | null>(null);
  const sweep = useRef<Sweep | null>(null);
  const swallowClick = useRef(false);
  const timer = useRef(0);
  const [band, setBand] = useState<Box | null>(null);
  useEffect(() => () => window.clearInterval(timer.current), []);
  // (the latest, for a tap that stays the same function: tiles then draw again only when their own tick changes)
  const now = useRef({ order, ticked, setTicked, tilesIn });
  now.current = { order, ticked, setTicked, tilesIn };

  const tap = useCallback((id: number, shift: boolean) => {
    const { order, ticked, setTicked } = now.current;
    const from = anchor.current === null ? -1 : order.indexOf(anchor.current);
    const to = order.indexOf(id);
    anchor.current = id;
    if (shift && from >= 0 && to >= 0) {
      const next = new Set(ticked);
      for (let k = Math.min(from, to); k <= Math.max(from, to); k++) next.add(order[k]!);
      setTicked(next);
    } else setTicked(toggled(ticked, id));
  }, []);

  const inArea = (client: Point): Point => {
    const el = area.current!;
    const r = el.getBoundingClientRect();
    return { x: client.x - r.left + el.scrollLeft, y: client.y - r.top + el.scrollTop };
  };

  const drawnIn = (box: Box) => {
    const ids: number[] = [];
    for (const tile of area.current!.querySelectorAll<HTMLElement>("[data-tick-id]")) {
      const r = tile.getBoundingClientRect();
      const t = inArea({ x: r.left, y: r.top });
      if (overlap(box, { left: t.x, top: t.y, width: r.width, height: r.height }))
        ids.push(Number(tile.dataset.tickId));
    }
    return ids;
  };

  const sweepTo = (s: Sweep) => {
    if (!area.current) return;
    const at = inArea(s.client);
    const box = {
      left: Math.min(s.from.x, at.x),
      top: Math.min(s.from.y, at.y),
      width: Math.abs(at.x - s.from.x),
      height: Math.abs(at.y - s.from.y),
    };
    setBand(box);
    const next = new Set(s.base);
    const find = now.current.tilesIn;
    for (const id of find ? find(box) : drawnIn(box)) {
      if (s.select) next.add(id);
      else next.delete(id);
    }
    now.current.setTicked(next);
  };

  const scrollOn = () => {
    const el = area.current;
    const s = sweep.current;
    if (!el || !s?.moved) return;
    const r = el.getBoundingClientRect();
    const edge = s.client.y < r.top ? s.client.y - r.top : s.client.y > r.bottom ? s.client.y - r.bottom : 0;
    if (!edge) return;
    el.scrollTop += Math.max(-60, Math.min(60, Math.round(edge / 2) || Math.sign(edge)));
    sweepTo(s);
  };

  const end = () => {
    if (sweep.current?.moved) swallowClick.current = true;
    sweep.current = null;
    setBand(null);
    window.clearInterval(timer.current);
  };

  const handlers = {
    onPointerDown: (e: ReactPointerEvent<HTMLDivElement>) => {
      swallowClick.current = false;
      if (e.pointerType !== "mouse" || e.button !== 0 || e.shiftKey || !area.current) return;
      const tile = (e.target as HTMLElement).closest<HTMLElement>("[data-tick-id]");
      const first = tile ? Number(tile.dataset.tickId) : null;
      if (first !== null) anchor.current = first;
      const client = { x: e.clientX, y: e.clientY };
      sweep.current = {
        from: inArea(client),
        client,
        base: new Set(ticked),
        select: first === null || !ticked.has(first),
        moved: false,
      };
    },
    onPointerMove: (e: ReactPointerEvent<HTMLDivElement>) => {
      const s = sweep.current;
      if (!s) return;
      if (!(e.buttons & 1)) return end();
      s.client = { x: e.clientX, y: e.clientY };
      if (!s.moved) {
        const at = inArea(s.client);
        if (Math.hypot(at.x - s.from.x, at.y - s.from.y) < MOVE) return;
        s.moved = true;
        area.current?.setPointerCapture?.(e.pointerId); // (the drag goes on outside the area)
        timer.current = window.setInterval(scrollOn, SCROLL_EVERY);
      }
      sweepTo(s);
    },
    onPointerUp: end,
    onPointerCancel: end,
    onClickCapture: (e: React.MouseEvent) => {
      if (!swallowClick.current) return;
      swallowClick.current = false;
      e.stopPropagation();
      e.preventDefault();
    },
  };

  const bandEl = band ? <div className="hp-sweep" style={band} aria-hidden /> : null;
  return { area, tap, handlers, band: bandEl };
}

export function overlap(a: Box, b: Box): boolean {
  return a.left < b.left + b.width && b.left < a.left + a.width && a.top < b.top + b.height && b.top < a.top + a.height;
}
