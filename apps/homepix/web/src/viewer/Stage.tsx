// SPDX-License-Identifier: AGPL-3.0-or-later
// One photo on the stage: fitted at first; the mouse wheel and a pinch zoom around the pointer, double-click
// or double-tap switch between fitted and 100%, dragging pans when zoomed; at fitted zoom a drag is a swipe
// (left/right: next/previous, up: info, down: close). Nothing shows until a sharp image has loaded (as the old
// homepix: never a blurry stand-in first): the screen image, or straight away the full photo on a screen bigger
// than the screen image; zooming in past the screen image loads the full photo. One CSS transform.
import { useGesture } from "@use-gesture/react";
import { useEffect, useRef, useState } from "react";
import {
  clampPan,
  type DragOutcome,
  dragOutcome,
  FITTED,
  fitScale,
  oneToOne,
  type Size,
  type View,
  wantsFull,
  wheelFactor,
  zoomAround,
} from "./zoom.ts";

const SCREEN_MAX = 2048;
const DOUBLE_TAP_MS = 300;

type Props = {
  size: Size; // the photo's own pixels
  screen: string;
  full?: string; // none for a video's frame
  alt: string;
  box?: Size; // the stage's size (measured when not given)
  onSwipe: (dir: Exclude<DragOutcome, "pan" | null>) => void;
  onError?: () => void; // the screen image won't load
  onShown?: (src: string, decoded?: number) => void; // the first sharp image is on screen (TEMPORARY: for timing)
};

function useBox(ref: React.RefObject<HTMLDivElement | null>, given?: Size): Size {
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

export function Stage({ size, screen, full, alt, box: givenBox, onSwipe, onError, onShown }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const box = useBox(ref, givenBox);
  const [view, setView] = useState<View>(FITTED);
  const dpr = window.devicePixelRatio || 1;
  // A screen bigger than the screen image: the full photo from the start (no sharpening after).
  const fullFirst = !!full && wantsFull(FITTED, size, box, dpr, SCREEN_MAX);
  const [shown, setShown] = useState<"none" | "screen" | "full">("none");
  const [needFull, setNeedFull] = useState(false);
  const lastTap = useRef(0);
  const live = useRef(view); // the view now, for gestures (never one captured when a drag began)
  live.current = view;
  const drag = useRef({ zoom: 1, pinched: false }); // the zoom a drag began at, and whether it had a pinch

  const at = (clientX: number, clientY: number) => {
    const r = ref.current?.getBoundingClientRect();
    return { x: clientX - (r?.left ?? 0), y: clientY - (r?.top ?? 0) };
  };
  const toggle = (point: { x: number; y: number }) =>
    setView((v) => (v.zoom > 1.001 ? FITTED : zoomAround(FITTED, oneToOne(size, box), point, size, box)));

  useEffect(() => {
    if (!needFull && full && wantsFull(view, size, box, dpr, SCREEN_MAX)) setNeedFull(true);
  }, [view, size, box, full, needFull, dpr]);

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
        const point = at(event.clientX, event.clientY);
        setView((v) => zoomAround(v, wheelFactor(dy), point, size, box));
      },
      onPinch: ({ origin: [ox, oy], movement: [ratio], memo, first }) => {
        drag.current.pinched = true;
        const start: View = first || !memo ? live.current : memo;
        setView(zoomAround(start, ratio, at(ox, oy), size, box));
        return start;
      },
      onDrag: ({ movement: [mx, my], delta: [dx, dy], last, tap, pinching, first, event }) => {
        if (first) drag.current = { zoom: live.current.zoom, pinched: !!pinching };
        if (pinching) {
          drag.current.pinched = true;
          return;
        }
        if (tap) {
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
        if (last) {
          const outcome = dragOutcome([mx, my], drag.current.zoom, drag.current.pinched);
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
          visibility: shown === "none" ? "hidden" : "visible",
        }}
      >
        {fullFirst ? (
          <img
            src={full}
            alt={alt}
            draggable={false}
            onLoad={() => {
              setShown("full");
              requestAnimationFrame(() => onShown?.(full, performance.now()));
            }}
            onError={onError}
          />
        ) : (
          <>
            <img
              src={screen}
              alt={alt}
              draggable={false}
              onLoad={(e) => {
                const img = e.currentTarget;
                setShown((s) => (s === "none" ? "screen" : s));
                (img.decode ? img.decode() : Promise.resolve())
                  .catch(() => {})
                  .then(() => {
                    const decoded = performance.now();
                    requestAnimationFrame(() => onShown?.(screen, decoded));
                  });
              }}
              onError={onError}
            />
            {needFull && full && (
              // Out of sight until it's downloaded and decoded, then swapped in at once: a phone drawing a
              // 12 MP photo as it arrives shows blank, then the photo filling in from the top.
              <img
                src={full}
                alt=""
                draggable={false}
                style={{ visibility: shown === "full" ? "visible" : "hidden" }}
                onLoad={(e) => {
                  const img = e.currentTarget;
                  (img.decode ? img.decode() : Promise.resolve()).catch(() => {}).then(() => setShown("full"));
                }}
              />
            )}
          </>
        )}
      </div>
    </div>
  );
}
