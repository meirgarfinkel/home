// SPDX-License-Identifier: AGPL-3.0-or-later
// The viewer (PIX-2.8): one item over the timeline, on black. A photo shows once its sharp image has loaded
// (never a blurry stand-in); the neighbours' images are loaded ahead so moving is instant.

import { useGesture } from "@use-gesture/react";
import { useEffect, useRef, useState } from "react";
import { getItem, type ItemInfo, openItem, showItem } from "../api.ts";
import type { useTimeline } from "../timeline/useTimeline.ts";
import { useTouch } from "../useTouch.ts";
import { Stage } from "./Stage.tsx";
import { reportShown } from "./timing.ts";
import { useIdle } from "./useIdle.ts";
import { type Current, type Neighbours, neighbours, type Place, useItems } from "./useItems.ts";
import { VideoPlayer } from "./VideoPlayer.tsx";
import { ViewerChrome } from "./ViewerChrome.tsx";
import { dragOutcome, preloadsFull } from "./zoom.ts";
import "./viewer.css";

type Timeline = ReturnType<typeof useTimeline>;

export const screenSrc = (c: { id: number; fingerprint: string }) => `/media/${c.id}/screen/${c.fingerprint}`;

type KeyProps = {
  /** Where to go from here, worked out when the key is pressed (never from a stale draw). */
  places: () => Neighbours;
  onGo: (place: Place) => void;
  onClose: () => void;
};

/** The viewer's keys for moving and closing (zoom, info and video keys live with those parts). */
export function ViewerKeys({ places, onGo, onClose }: KeyProps) {
  const latest = useRef({ places, onGo, onClose });
  latest.current = { places, onGo, onClose };
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const { places, onGo, onClose } = latest.current;
      const to = (pick: (n: Neighbours) => Place | null) => {
        e.preventDefault();
        const p = pick(places());
        if (p) onGo(p);
      };
      switch (e.key) {
        case "ArrowRight":
        case "PageDown":
          return to((n) => n.next);
        case "ArrowLeft":
        case "PageUp":
          return to((n) => n.prev);
        case " ":
          if (places().current?.kind !== "v") to((n) => n.next); // on a video, Space plays and pauses
          return;
        case "Home":
          return to((n) => n.first);
        case "End":
          return to((n) => n.last);
        case "Enter":
          if (places().current?.kind !== "v") e.preventDefault(); // never presses something under the viewer
          return;
        case "Escape":
          e.preventDefault();
          onClose();
          return;
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
  return null;
}

const SCREEN = 2048; // the screen image's longest side

const fullSrc = (it: { id: number; fingerprint: string }) => `/media/${it.id}/full/${it.fingerprint}`;

/** The item's image is asked for at once (not after its info), and the neighbours' are loaded ahead. */
function usePreload(items: { current: Place | null; prev: Place | null; next: Place | null }, timeline: Timeline) {
  useEffect(() => {
    const full = preloadsFull({ w: window.innerWidth, h: window.innerHeight }, window.devicePixelRatio || 1, SCREEN);
    for (const p of [items.current, items.next, items.prev]) {
      if (!p) continue;
      const list = timeline.items(p.month);
      const i = list?.ids.indexOf(p.id) ?? -1;
      if (!list || i < 0) continue;
      const it = { id: p.id, fingerprint: list.fingerprints[i]! };
      // On a screen bigger than the screen image, the stage shows the full photo: load that ahead instead.
      new Image().src = full && list.kinds[i] !== "v" ? fullSrc(it) : screenSrc(it);
    }
  }, [items.current, items.next, items.prev, timeline]);
}

type Props = {
  owner: boolean;
  timeline: Timeline;
  at: Place;
  onGo: (place: Place) => void;
  onClose: () => void;
};

/** What's known about the item now (its own pixel size, date, camera…), asked for when it's shown. */
export function useItemInfo(id: number): ItemInfo | null {
  const [info, setInfo] = useState<ItemInfo | null>(null);
  useEffect(() => {
    let live = true;
    setInfo(null);
    getItem(id)
      .then((i) => live && setInfo(i))
      .catch(() => {});
    return () => {
      live = false;
    };
  }, [id]);
  return info;
}

export function Viewer({ owner, timeline, at, onGo: go, onClose }: Props) {
  const items = useItems(timeline, at);
  // Where the viewer is, updated the moment it moves (before it redraws), so keys pressed quickly in a row
  // (or a held arrow key) each move from the right place.
  const here = useRef(at);
  here.current = at;
  const onGo = (p: Place) => {
    here.current = p;
    go(p);
  };
  usePreload(items, timeline);
  const info = useItemInfo(at.id);
  const touch = useTouch();
  const idle = useIdle(2000);
  const [infoOpen, setInfoOpen] = useState(false);
  // The viewer takes the focus (so keys never reach the timeline under it) and gives it back on closing.
  const root = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const before = document.activeElement as HTMLElement | null;
    root.current?.focus();
    return () => before?.focus?.();
  }, []);
  const c = items.current;
  const mine = info?.id === c?.id ? info : null;
  const onSwipe = (dir: "next" | "prev" | "up" | "down") => {
    if (dir === "next" && items.next) onGo(items.next);
    else if (dir === "prev" && items.prev) onGo(items.prev);
    else if (dir === "up") setInfoOpen(true);
    else if (dir === "down") {
      if (infoOpen) setInfoOpen(false);
      else onClose();
    }
  };
  return (
    <div
      ref={root}
      tabIndex={-1}
      className={infoOpen && !touch ? "hp-viewer has-info" : "hp-viewer"}
      role="dialog"
      aria-label="Photo"
    >
      {c && c.kind === "v" ? (
        <Swipeable key={c.id} onSwipe={onSwipe}>
          <VideoPlayer
            src={`/media/${c.id}/video`}
            poster={screenSrc(c)}
            owner={owner}
            idle={idle}
            offline={mine?.offline}
            onOpenElsewhere={() => openItem(at.id).catch(() => {})}
          />
        </Swipeable>
      ) : (
        c && <Picture key={c.id} current={c} info={mine} onSwipe={onSwipe} />
      )}
      <ViewerChrome
        touch={touch}
        idle={idle}
        infoOpen={infoOpen}
        owner={owner}
        info={info}
        onBack={onClose}
        onToggleInfo={() => setInfoOpen((o) => !o)}
        onOpenElsewhere={() => openItem(at.id).catch(() => {})}
        onShowInFolder={() => showItem(at.id).catch(() => {})}
      />
      <ViewerKeys places={() => neighbours(timeline, here.current)} onGo={onGo} onClose={onClose} />
    </div>
  );
}

type PictureProps = {
  current: Current;
  info: ItemInfo | null;
  onSwipe: (dir: "next" | "prev" | "up" | "down") => void;
};

/** The photo's pixels: from the file, or (unplugged, unreadable) its shape at the screen image's size. */
function pixels(info: ItemInfo | null): { w: number; h: number } | null {
  if (info?.dimensions) return { w: info.dimensions[0], h: info.dimensions[1] };
  if (!info?.shape) return null;
  const [w, h] = info.shape;
  const k = SCREEN / Math.max(w, h);
  return { w: Math.round(w * k), h: Math.round(h * k) };
}

function Picture({ current, info, onSwipe }: PictureProps) {
  const [broken, setBroken] = useState(false);
  const size = pixels(info);
  const video = current.kind === "v";
  const note = info?.offline
    ? `This ${video ? "video" : "photo"}'s drive is unplugged.`
    : broken
      ? "This photo can't be shown."
      : null;
  return (
    <>
      {size ? (
        <Stage
          size={size}
          screen={screenSrc(current)}
          full={video || info?.offline ? undefined : fullSrc(current)}
          alt={video ? "Video" : "Photo"}
          onSwipe={onSwipe}
          onError={() => setBroken(true)}
          onShown={(src, decoded) => reportShown(current.id, src, decoded)}
        />
      ) : (
        <Swipeable onSwipe={onSwipe}>
          <div className="hp-viewer__waiting" />
        </Swipeable>
      )}
      {note && <p className="hp-viewer__note">{note}</p>}
    </>
  );
}

/** Swipes over a video (it doesn't zoom): left and right move, up shows the info, down closes. */
function Swipeable({
  onSwipe,
  children,
}: {
  onSwipe: (dir: "next" | "prev" | "up" | "down") => void;
  children: React.ReactNode;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useGesture(
    {
      onDrag: ({ movement, last, tap, event }) => {
        if (!last || tap) return;
        if ((event.target as Element | null)?.closest?.(".hp-video__controls")) return; // a scrub, not a swipe
        const outcome = dragOutcome(movement, 1);
        if (outcome && outcome !== "pan") onSwipe(outcome);
      },
    },
    { target: ref, drag: { filterTaps: true, pointer: { touch: true } } },
  );
  return (
    <div ref={ref} className="hp-swipeable">
      {children}
    </div>
  );
}
