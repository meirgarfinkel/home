// SPDX-License-Identifier: AGPL-3.0-or-later
// How many tiles across: − and + step through STEPS; Ctrl + scroll wheel, Ctrl + / Ctrl − and a two-finger
// pinch do the same. Each device remembers its own size.
//
// The wheel is caught (with a listener that may cancel it, so the browser's own zoom doesn't happen) only
// while Ctrl is held. Such a listener makes the browser wait for the page before every scroll step, so with
// it there all the time, plain scrolling lagged.
import { useCallback, useEffect, useRef, useState } from "react";
import { defaultCols, STEPS } from "./layout.ts";

const KEY = "homepix.cols";
const PINCH = 1.25; // a pinch this much wider or narrower is one step

function stored(): number | null {
  try {
    const n = Number(localStorage.getItem(KEY));
    return (STEPS as readonly number[]).includes(n) ? n : null;
  } catch {
    return null;
  }
}

/** One step bigger (fewer across) or smaller (more across), staying within STEPS. */
export function step(cols: number, bigger: boolean): number {
  const i = (STEPS as readonly number[]).indexOf(cols);
  const next = Math.min(STEPS.length - 1, Math.max(0, (i < 0 ? 2 : i) + (bigger ? 1 : -1)));
  return STEPS[next]!;
}

/** `enabled`: false while the viewer is open over the timeline (its keys and pinch are the viewer's then). */
export function useCols(width: number, enabled = true): [number, (cols: number) => void] {
  const [cols, setState] = useState(() => stored() ?? defaultCols(width));
  const current = useRef(cols);
  current.current = cols;

  const setCols = useCallback((next: number) => {
    setState(next);
    try {
      localStorage.setItem(KEY, String(next));
    } catch {
      // private window or blocked storage: the size just isn't remembered
    }
  }, []);

  useEffect(() => {
    if (!enabled) return;
    const onWheel = (e: WheelEvent) => {
      if (!e.ctrlKey || e.deltaY === 0) return;
      e.preventDefault();
      setCols(step(current.current, e.deltaY < 0));
    };
    let catching = false;
    const catchWheel = (on: boolean) => {
      if (on === catching) return;
      catching = on;
      if (on) window.addEventListener("wheel", onWheel, { passive: false });
      else window.removeEventListener("wheel", onWheel);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Control" || e.key === "Meta") {
        catchWheel(true);
        return;
      }
      if (!(e.ctrlKey || e.metaKey)) return;
      if (e.key === "+" || e.key === "=") {
        e.preventDefault();
        setCols(step(current.current, true));
      } else if (e.key === "-") {
        e.preventDefault();
        setCols(step(current.current, false));
      }
    };
    const onKeyUp = (e: KeyboardEvent) => {
      if (e.key === "Control" || e.key === "Meta") catchWheel(false);
    };
    const onBlur = () => catchWheel(false);
    const touches = new Map<number, { x: number; y: number }>();
    let start = 0;
    const spread = () => {
      const [a, b] = [...touches.values()];
      return a && b ? Math.hypot(a.x - b.x, a.y - b.y) : 0;
    };
    const onDown = (e: PointerEvent) => {
      if (e.pointerType !== "touch") return;
      touches.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (touches.size === 2) start = spread();
    };
    const onMove = (e: PointerEvent) => {
      if (!touches.has(e.pointerId)) return;
      touches.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (touches.size !== 2 || !start) return;
      const ratio = spread() / start;
      if (ratio > PINCH || ratio < 1 / PINCH) {
        setCols(step(current.current, ratio > 1));
        start = spread();
      }
    };
    const onUp = (e: PointerEvent) => {
      touches.delete(e.pointerId);
      if (touches.size < 2) start = 0;
    };
    window.addEventListener("keydown", onKey);
    window.addEventListener("keyup", onKeyUp);
    window.addEventListener("blur", onBlur);
    window.addEventListener("pointerdown", onDown);
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
    window.addEventListener("pointercancel", onUp);
    return () => {
      catchWheel(false);
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("keyup", onKeyUp);
      window.removeEventListener("blur", onBlur);
      window.removeEventListener("pointerdown", onDown);
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
      window.removeEventListener("pointercancel", onUp);
    };
  }, [setCols, enabled]);

  return [cols, setCols];
}
