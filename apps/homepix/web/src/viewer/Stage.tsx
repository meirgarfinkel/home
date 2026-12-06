// SPDX-License-Identifier: AGPL-3.0-or-later
// One photo on the stage: fitted at first; the mouse wheel and a pinch zoom around the pointer, double-click
// or double-tap switch between fitted and 100%, dragging pans when zoomed; at fitted zoom a drag is a swipe
// (left/right: next/previous, up: info, down: close). The photo's preview, then its sharp image in the same
// rectangle (Photo.tsx): the smallest size that covers what's shown; zooming steps up to bigger ones, each out
// of sight until it has arrived and decoded. One CSS transform.
import { useGesture } from "@use-gesture/react";
import { useEffect, useRef, useState } from "react";
import { Photo } from "./Photo.tsx";
import {
  clampPan,
  type DragOutcome,
  dragOutcome,
  FITTED,
  fitScale,
  type Level,
  levelRank,
  needPx,
  oneToOne,
  type Size,
  sharpLevel,
  type View,
  wheelFactor,
  zoomAround,
} from "./zoom.ts";

const DOUBLE_TAP_MS = 300;

type Props = {
  size: Size; // the photo's own pixels (or its shape at a camera's size, until its info comes)
  src: (level: Level) => string; // its sharp image at a size
  preview?: string;
  canFull: boolean; // it has a full file (not a video's frame, not unplugged)
  delay?: number; // just opened: a sharp image arriving within this shows directly (no preview flash)
  alt: string;
  box?: Size; // the stage's size (measured when not given)
  onSwipe: (dir: Exclude<DragOutcome, "pan" | null>) => void;
  onError?: () => void; // the sharp image won't load
  onSharp?: () => void; // its first sharp image is on screen
  onTap?: () => void; // a tap or click on the photo (it puts the info away)
  /** A sideways drag at fitted zoom: follows the finger (`done` on release, with its speed in px/ms). */
  onSlide?: Slide;
  /** Drawn over the photo, in its own coordinates (it zooms and pans with it); `--hp-unscale` undoes the
   * layer's scale, for lines and words that stay their size on screen. */
  overlay?: React.ReactNode;
};

export type Slide = (mx: number, done: boolean, vx: number) => void;

export function useBox(ref: React.RefObject<HTMLDivElement | null>, given?: Size): Size {
  const [box, setBox] = useState<Size>(given ?? { w: window.innerWidth, h: window.innerHeight });
  useEffect(() => {
    if (given) return;
    const el = ref.current;
    if (!el) return;
    const read = () => setBox({ w: el.clientWidth || window.innerWidth, h: el.clientHeight || window.innerHeight });
    read();
    const observer = new ResizeObserver(read);
    observer.observe(el);
    return () => observer.disconnect();
  }, [ref, given]);
  return given ?? box;
}

export function Stage(props: Props) {
  const {
    size,
    src,
    preview,
    canFull,
    delay = 0,
    alt,
    box: givenBox,
    onSwipe,
    onError,
    onSharp,
    onSlide,
    onTap,
    overlay,
  } = props;
  const ref = useRef<HTMLDivElement>(null);
  const box = useBox(ref, givenBox);
  const [view, setView] = useState<View>(FITTED);
  // Ready for moving (will-change) only while it moves: kept so all the time, a phone keeps the layer drawn at the
  // biggest size it reached, and zoomed back out part of the photo stays black.
  const [moving, setMoving] = useState(false);
  const still = useRef<ReturnType<typeof setTimeout>>(undefined);
  const move = (on: boolean) => {
    clearTimeout(still.current);
    if (on) setMoving(true);
    else still.current = setTimeout(() => setMoving(false), 250);
  };
  useEffect(() => () => clearTimeout(still.current), []);
  const dpr = window.devicePixelRatio || 1;
  const levelFor = (v: View): Level => {
    const level = sharpLevel(needPx(v, size, box, dpr), size);
    return level === "full" && !canFull ? 2048 : level;
  };
  const [first] = useState(() => levelFor(FITTED)); // the sharp image it opens with
  const [upgrades, setUpgrades] = useState<Level[]>([]); // bigger ones asked for while zooming, in order
  const [upgraded, setUpgraded] = useState<Level | null>(null); // the biggest that has arrived
  const lastTap = useRef(0);
  const live = useRef(view); // the view now, for gestures (never one captured when a drag began)
  live.current = view;
  // the zoom a drag began at, whether it had a pinch, and which way it goes (decided after a few pixels)
  const drag = useRef<{ zoom: number; pinched: boolean; axis: "x" | "y" | null }>({
    zoom: 1,
    pinched: false,
    axis: null,
  });

  const at = (clientX: number, clientY: number) => {
    const r = ref.current?.getBoundingClientRect();
    return { x: clientX - (r?.left ?? 0), y: clientY - (r?.top ?? 0) };
  };
  const toggle = (point: { x: number; y: number }) =>
    setView((v) => (v.zoom > 1.001 ? FITTED : zoomAround(FITTED, oneToOne(size, box), point, size, box)));

  // biome-ignore lint/correctness/useExhaustiveDependencies: levelFor reads size, box and canFull
  useEffect(() => {
    const want = levelFor(view);
    const top = upgrades.at(-1) ?? first;
    if (levelRank(want) > levelRank(top)) setUpgrades((u) => [...u, want]);
  }, [view, size, box, canFull, first, upgrades]);

  // Listened to once (see VideoPlayer): a listener swapped on a redraw misses the key that wakes the bar.
  const dims = useRef({ size, box });
  dims.current = { size, box };
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const { size, box } = dims.current;
      const middle = { x: box.w / 2, y: box.h / 2 };
      if (e.key === "+" || e.key === "=") setView((v) => zoomAround(v, 1.25, middle, size, box));
      else if (e.key === "-") setView((v) => zoomAround(v, 1 / 1.25, middle, size, box));
      else if (e.key === "0") setView(FITTED);
      else if (e.key === "1") setView(zoomAround(FITTED, oneToOne(size, box), middle, size, box));
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useGesture(
    {
      onWheel: ({ event, delta: [, dy] }) => {
        event.preventDefault();
        move(true);
        move(false); // (a wheel has no end: still once it stops)
        const point = at(event.clientX, event.clientY);
        setView((v) => zoomAround(v, wheelFactor(dy), point, size, box));
      },
      onPinchStart: () => move(true),
      onPinchEnd: () => move(false),
      onDragStart: () => move(true),
      onDragEnd: () => move(false),
      onPinch: ({ origin: [ox, oy], movement: [ratio], memo, first }) => {
        drag.current.pinched = true;
        const start: View = first || !memo ? live.current : memo;
        setView(zoomAround(start, ratio, at(ox, oy), size, box));
        return start;
      },
      onDrag: ({
        movement: [mx, my],
        delta: [dx, dy],
        velocity: [vx],
        direction: [wx],
        last,
        tap,
        pinching,
        first,
        event,
      }) => {
        if (first) drag.current = { zoom: live.current.zoom, pinched: !!pinching, axis: null };
        const d = drag.current;
        if (pinching) {
          if (!d.pinched && d.axis === "x") onSlide?.(0, true, 0); // a slide turned pinch: spring back
          d.pinched = true;
          return;
        }
        if (tap) {
          // a tap on something drawn over the photo (a face's box): the drag holds the pointer, so the tap
          // never reaches it as a click of its own
          const e = event as PointerEvent;
          const hit = document.elementFromPoint?.(e.clientX, e.clientY)?.closest<HTMLElement>("[data-stage-tap]");
          if (hit && !hit.contains(e.target as Node)) {
            hit.click();
            return;
          }
          onTap?.();
          const now = Date.now();
          if (now - lastTap.current < DOUBLE_TAP_MS && (event as PointerEvent).pointerType === "touch") {
            const e = event as PointerEvent;
            toggle(at(e.clientX, e.clientY));
          }
          lastTap.current = now;
          return;
        }
        // Pans by each step from the view as it is now, so a zoom made meanwhile (a pinch, a key) stays.
        setView((v) => (v.zoom > 1.001 ? clampPan({ zoom: v.zoom, x: v.x + dx, y: v.y + dy }, size, box) : v));
        const fitted = d.zoom <= 1.001 && !d.pinched;
        if (fitted && !d.axis && Math.hypot(mx, my) > 8) d.axis = Math.abs(mx) > Math.abs(my) ? "x" : "y";
        if (fitted && d.axis === "x" && onSlide) {
          onSlide(mx, !!last, vx * wx);
          return;
        }
        if (last) {
          const outcome = dragOutcome([mx, my], d.zoom, d.pinched);
          if (outcome && outcome !== "pan") onSwipe(outcome);
        }
      },
    },
    {
      target: ref,
      eventOptions: { passive: false },
      drag: { filterTaps: true },
      pinch: { pinchOnWheel: false }, // a trackpad pinch (Ctrl + wheel) zooms through onWheel alone
    },
  );

  const scale = fitScale(size, box) * view.zoom;
  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: double-click is the mouse's shortcut; the keys 1 and 0 do the same
    <div
      ref={ref}
      className="hp-stage"
      onDoubleClick={(e) => toggle(at(e.clientX, e.clientY))}
      onDragStart={(e) => e.preventDefault()} // the browser's own image drag would take the pointer from panning
    >
      <div
        className="hp-stage__layer"
        style={{
          width: size.w,
          height: size.h,
          transform: `translate(-50%, -50%) translate(${view.x}px, ${view.y}px) scale(${scale})`,
          willChange: moving ? "transform" : undefined,
          ["--hp-unscale" as string]: String(1 / scale),
        }}
      >
        <Photo
          preview={preview}
          sharp={src(first)}
          priority="high"
          delay={delay}
          alt={alt}
          onSharp={onSharp}
          onError={onError}
        />
        {upgrades.map((level) => (
          // Out of sight until it's downloaded and decoded, then swapped in at once: a phone drawing a
          // 12 MP photo as it arrives shows blank, then the photo filling in from the top.
          <img
            key={level}
            src={src(level)}
            alt=""
            draggable={false}
            style={{ visibility: upgraded && levelRank(upgraded) >= levelRank(level) ? "visible" : "hidden" }}
            onLoad={(e) => {
              const img = e.currentTarget;
              (img.decode ? img.decode() : Promise.resolve())
                .catch(() => {})
                .then(() => setUpgraded((u) => (u && levelRank(u) >= levelRank(level) ? u : level)));
            }}
          />
        ))}
        {overlay}
      </div>
    </div>
  );
}
