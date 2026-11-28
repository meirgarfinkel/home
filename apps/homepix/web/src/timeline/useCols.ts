// SPDX-License-Identifier: AGPL-3.0-or-later
// How many tiles across: − and + step through STEPS; Ctrl + scroll wheel, Ctrl + / Ctrl − and a two-finger
// pinch do the same. Each device remembers its own size.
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

export function useCols(width: number): [number, (cols: number) => void] {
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
    const onWheel = (e: WheelEvent) => {
      if (!e.ctrlKey || e.deltaY === 0) return;
      e.preventDefault();
      setCols(step(current.current, e.deltaY < 0));
    };
    const onKey = (e: KeyboardEvent) => {
      if (!(e.ctrlKey || e.metaKey)) return;
      if (e.key === "+" || e.key === "=") {
        e.preventDefault();
        setCols(step(current.current, true));
      } else if (e.key === "-") {
        e.preventDefault();
        setCols(step(current.current, false));
      }
    };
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
    window.addEventListener("wheel", onWheel, { passive: false });
    window.addEventListener("keydown", onKey);
    window.addEventListener("pointerdown", onDown);
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
    window.addEventListener("pointercancel", onUp);
    return () => {
      window.removeEventListener("wheel", onWheel);
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("pointerdown", onDown);
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
      window.removeEventListener("pointercancel", onUp);
    };
  }, [setCols]);

  return [cols, setCols];
}
