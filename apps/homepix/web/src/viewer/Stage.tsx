// SPDX-License-Identifier: AGPL-3.0-or-later
// One photo on the stage: fitted at first; the mouse wheel and a pinch zoom around the pointer, double-click
// or double-tap switch between fitted and 100%, dragging pans when zoomed; at fitted zoom a drag is a swipe
// (left/right: next/previous, up: info, down: close). The thumbnail shows at once, then the screen image, then
// the full photo once it's shown bigger than the screen image. Moved and scaled by one CSS transform.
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
  thumb: string;
  screen: string;
  full?: string; // none for a video's frame
  alt: string;
  box?: Size; // the stage's size (measured when not given)
  onSwipe: (dir: Exclude<DragOutcome, "pan" | null>) => void;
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

export function Stage({ size, thumb, screen, full, alt, box: givenBox, onSwipe }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  const box = useBox(ref, givenBox);
  const [view, setView] = useState<View>(FITTED);
  const [shown, setShown] = useState<"thumb" | "screen" | "full">("thumb");
  const [needFull, setNeedFull] = useState(false);
  const lastTap = useRef(0);

  const at = (clientX: number, clientY: number) => {
    const r = ref.current?.getBoundingClientRect();
    return { x: clientX - (r?.left ?? 0), y: clientY - (r?.top ?? 0) };
  };
  const toggle = (point: { x: number; y: number }) =>
    setView((v) => (v.zoom > 1.001 ? FITTED : zoomAround(FITTED, oneToOne(size, box), point, size, box)));

  useEffect(() => {
    if (!needFull && full && wantsFull(view, size, box, window.devicePixelRatio || 1, SCREEN_MAX)) setNeedFull(true);
  }, [view, size, box, full, needFull]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const middle = { x: box.w / 2, y: box.h / 2 };
      if (e.key === "+" || e.key === "=") setView((v) => zoomAround(v, 1.25, middle, size, box));
      else if (e.key === "-") setView((v) => zoomAround(v, 1 / 1.25, middle, size, box));
      else if (e.key === "0") setView(FITTED);
      else if (e.key === "1") setView(zoomAround(FITTED, oneToOne(size, box), middle, size, box));
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [size, box]);

  useGesture(
    {
      onWheel: ({ event, delta: [, dy] }) => {
        event.preventDefault();
        const point = at(event.clientX, event.clientY);
        setView((v) => zoomAround(v, wheelFactor(dy), point, size, box));
      },
      onPinch: ({ origin: [ox, oy], movement: [ratio], memo, first }) => {
        const start: View = first || !memo ? view : memo;
        setView(zoomAround(start, ratio, at(ox, oy), size, box));
        return start;
      },
      onDrag: ({ movement: [mx, my], last, tap, pinching, memo, first, event }) => {
        if (pinching) return memo;
        if (tap) {
          const now = Date.now();
          if (now - lastTap.current < DOUBLE_TAP_MS && (event as PointerEvent).pointerType === "touch") {
            const e = event as PointerEvent;
            toggle(at(e.clientX, e.clientY));
          }
          lastTap.current = now;
          return memo;
        }
        const start: View = first || !memo ? view : memo;
        if (start.zoom > 1.001) {
          setView(clampPan({ zoom: start.zoom, x: start.x + mx, y: start.y + my }, size, box));
          return start;
        }
        if (last) {
          const outcome = dragOutcome([mx, my], start.zoom);
          if (outcome && outcome !== "pan") onSwipe(outcome);
        }
        return start;
      },
    },
    { target: ref, eventOptions: { passive: false }, drag: { filterTaps: true } },
  );

  const scale = fitScale(size, box) * view.zoom;
  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: double-click is the mouse's shortcut; the keys 1 and 0 do the same
    <div ref={ref} className="hp-stage" onDoubleClick={(e) => toggle(at(e.clientX, e.clientY))}>
      <div
        className="hp-stage__layer"
        style={{
          width: size.w,
          height: size.h,
          transform: `translate(-50%, -50%) translate(${view.x}px, ${view.y}px) scale(${scale})`,
        }}
      >
        {shown === "thumb" && <img className="hp-stage__thumb" src={thumb} alt="" />}
        <img src={screen} alt={alt} onLoad={() => setShown((s) => (s === "thumb" ? "screen" : s))} />
        {needFull && full && <img src={full} alt="" onLoad={() => setShown("full")} />}
      </div>
    </div>
  );
}
