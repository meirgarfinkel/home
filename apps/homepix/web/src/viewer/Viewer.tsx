// SPDX-License-Identifier: AGPL-3.0-or-later
// The viewer (PIX-2.8): one item over the timeline, on black. A photo shows once its sharp image has loaded
// (never a blurry stand-in); the neighbours' images and info are loaded ahead so moving is instant. A sideways
// drag slides the photo with its neighbour beside it, as Google Photos on a phone; the keys move at once.

import { useGesture } from "@use-gesture/react";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import {
  deleteItem,
  type Face,
  getItem,
  getItemFaces,
  type ItemInfo,
  openItem,
  type Rotated,
  rotateItem,
  showItem,
} from "../api.ts";
import type { useTimeline } from "../timeline/useTimeline.ts";
import { useTouch } from "../useTouch.ts";
import { FaceBoxes } from "./FaceBoxes.tsx";
import { FaceDialog } from "./FaceDialog.tsx";
import { Photo } from "./Photo.tsx";
import { type Slide, Stage, useBox } from "./Stage.tsx";
import { firstLevel, levelSrc, previewSrc, screenBox, shapeSize } from "./sources.ts";
import { useIdle } from "./useIdle.ts";
import { type Current, type Neighbours, neighbours, type Place, useItems } from "./useItems.ts";
import { VideoPlayer } from "./VideoPlayer.tsx";
import { ViewerChrome } from "./ViewerChrome.tsx";
import { dragOutcome, fitScale, type Size, slideOutcome } from "./zoom.ts";
import "./viewer.css";

type Timeline = ReturnType<typeof useTimeline>;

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
      // a video's seek bar, the ☰ menu or a text field keeps its own keys
      if ((e.target as Element | null)?.closest?.(KEEP_THEIR_KEYS)) return;
      if (document.querySelector(".ds-dialog__overlay")) return; // a dialog over the photo (a face's) keeps them
      const { places, onGo, onClose } = latest.current;
      const to = (pick: (n: Neighbours) => Place | null, wait = false) => {
        e.preventDefault();
        e.stopPropagation(); // the top bar is a toolbar: its arrow keys would move the focus along it instead
        const p = pick(places());
        if (p) return onGo(p);
        // Home and End go to the library's first and last month, which may not have loaded yet: wait for it
        if (!wait) return;
        let tries = 20; // up to 2 s
        const retry = () => {
          const q = pick(latest.current.places());
          if (q) latest.current.onGo(q);
          else if (--tries > 0) setTimeout(retry, 100);
        };
        setTimeout(retry, 100);
      };
      switch (e.key) {
        case "ArrowRight":
        case "PageDown":
          return to((n) => n.next);
        case "ArrowLeft":
        case "PageUp":
          return to((n) => n.prev);
        case " ":
          if (places().current?.kind !== "v") {
            e.preventDefault();
            const n = places().next;
            if (n) onGo(n);
          } // on a video, Space plays and pauses
          return;
        case "Home":
          return to((n) => n.first, true);
        case "End":
          return to((n) => n.last, true);
        case "Enter":
          if (places().current?.kind !== "v") e.preventDefault(); // never presses something under the viewer
          return;
        case "Escape":
          e.preventDefault();
          onClose();
          return;
      }
    };
    // first (capturing): before a focused button in the top bar takes the arrow keys
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, []);
  return null;
}

const KEEP_THEIR_KEYS = '[role="slider"], [role="menu"], [role="menuitem"], [role="listbox"], input, textarea, select';

/** Item info, asked for once per item while the viewer is open (the neighbours' ahead of time). */
type InfoCache = Map<number, Promise<ItemInfo>>;
const known = new WeakMap<InfoCache, Map<number, ItemInfo>>();

function askInfo(cache: InfoCache, id: number): Promise<ItemInfo> {
  let p = cache.get(id);
  if (!p) {
    p = getItem(id);
    cache.set(id, p);
    p.then(
      (i) => {
        const m = known.get(cache) ?? new Map<number, ItemInfo>();
        known.set(cache, m);
        m.set(id, i);
      },
      () => cache.delete(id), // asked again next time
    );
  }
  return p;
}

/** The neighbours' info is loaded ahead (their images load in the strip beside the photo, where the browser
 * can cancel them when they're swiped past: nothing is loaded through `new Image()`, which can't be). */
function useNeighbourInfo(items: { prev: Place | null; next: Place | null }, cache: InfoCache) {
  useEffect(() => {
    for (const p of [items.next, items.prev]) if (p) askInfo(cache, p.id).catch(() => {});
  }, [items.next, items.prev, cache]);
}

/** The faces in the item shown (none for a video), asked for again after a change to people (`version`). Only
 * ever the faces of the item they were asked for: never the last photo's on the next while its own come. */
function useFaces(id: number, video: boolean, version: number): Face[] {
  const [got, setGot] = useState<{ item: number; faces: Face[] } | null>(null);
  useEffect(() => {
    if (video) return;
    let live = true;
    void version;
    getItemFaces(id)
      .then((r) => live && setGot({ item: id, faces: r.faces }))
      .catch(() => live && setGot(null)); // (no boxes; the viewer goes on)
    return () => {
      live = false;
    };
  }, [id, video, version]);
  return !video && got?.item === id ? got.faces : [];
}

const INFO_KEY = "homepix.info";

/** Whether the info is open. On the computer it's remembered: left open, it's open on the next photo, also one
 * opened later from the library (the owner's wish, like Google Photos'). A phone's sheet starts put away. */
function useInfoOpen(touch: boolean): [boolean, (to: boolean | ((open: boolean) => boolean)) => void] {
  const [open, setOpen] = useState(() => !touch && localStorage.getItem(INFO_KEY) === "1");
  const set = (to: boolean | ((open: boolean) => boolean)) =>
    setOpen((o) => {
      const next = typeof to === "function" ? to(o) : to;
      if (!touch) localStorage.setItem(INFO_KEY, next ? "1" : "0");
      return next;
    });
  return [open, set];
}

const FACES_KEY = "homepix.faces";

/** Whether the boxes on the faces show (remembered; off at first), and N to turn them on and off. */
function useFacesShown(): [boolean, () => void] {
  const [on, setOn] = useState(() => localStorage.getItem(FACES_KEY) === "1");
  const toggle = () =>
    setOn((o) => {
      localStorage.setItem(FACES_KEY, o ? "0" : "1");
      return !o;
    });
  const flip = useRef(toggle);
  flip.current = toggle;
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey || e.altKey || (e.key !== "n" && e.key !== "N")) return;
      if (e.target instanceof Element && e.target.closest(KEEP_THEIR_KEYS)) return; // (typing a name)
      if (document.querySelector(".ds-dialog__overlay")) return; // (a dialog is open over the photo)
      flip.current();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
  return [on, toggle];
}

type Props = {
  owner: boolean;
  timeline: Timeline;
  at: Place;
  onGo: (place: Place) => void;
  onClose: () => void;
  onChanged?: () => void; // a change to files was made (the app's menu shows it, with Undo)
  version?: number; // changes to people so far: the faces are asked for again when it changes
  onPeopleChange?: (done: Promise<unknown>) => Promise<void>; // a change to who's who (Undo shows it)
  onPerson?: (id: number) => void; // someone's page
};

/** What's known about the item now (its own pixel size, date, camera…): at once if it was loaded ahead. */
function useItemInfo(id: number, cache: InfoCache, again = 0): ItemInfo | null {
  const ready = known.get(cache)?.get(id) ?? null;
  const [info, setInfo] = useState<ItemInfo | null>(ready);
  useEffect(() => {
    let live = true;
    void again; // (asked again after a change to the file: a rotate)
    if (!known.get(cache)?.has(id)) setInfo(null);
    askInfo(cache, id)
      .then((i) => live && setInfo(i))
      .catch(() => {});
    return () => {
      live = false;
    };
  }, [id, cache, again]);
  return info?.id === id ? info : ready;
}

const GAP = 16; // px of black between photos as they slide
const SLIDE_MS = 220;

/** The strip that holds the photo and its neighbours: follows a sideways drag, then slides on or back. */
function useSlide(onGo: (p: Place) => void, items: { prev: Place | null; next: Place | null }, at: Place) {
  const strip = useRef<HTMLDivElement>(null);
  const latest = useRef({ onGo, items });
  latest.current = { onGo, items };
  const moving = useRef(false);
  const put = (x: number, ms = 0) => {
    const el = strip.current;
    if (!el) return;
    el.style.transition = ms ? `transform ${ms}ms ease-out` : "none";
    el.style.transform = x ? `translateX(${x}px)` : "";
  };
  // once the next photo is the current one, the strip is back in the middle (before it's drawn)
  // biome-ignore lint/correctness/useExhaustiveDependencies: on every move to another item
  useLayoutEffect(() => {
    moving.current = false;
    put(0);
  }, [at.id]);
  const slide: Slide = (mx, done, vx) => {
    if (moving.current) return;
    const { items, onGo } = latest.current;
    const width = strip.current?.clientWidth || window.innerWidth;
    const edge = (mx < 0 && !items.next) || (mx > 0 && !items.prev);
    if (!done) {
      put(edge ? mx / 4 : mx); // at the first or last photo it gives a little, no more
      return;
    }
    const way = slideOutcome(mx, vx, width);
    const to = way === "next" ? items.next : way === "prev" ? items.prev : null;
    const still = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    if (!to) return put(0, still ? 0 : SLIDE_MS);
    if (still) return onGo(to);
    moving.current = true;
    put(way === "next" ? -(width + GAP) : width + GAP, SLIDE_MS);
    setTimeout(() => onGo(to), SLIDE_MS);
  };
  return { strip, slide };
}

export function Viewer({
  owner,
  timeline,
  at,
  onGo: go,
  onClose,
  onChanged,
  version = 0,
  onPeopleChange,
  onPerson,
}: Props) {
  const items = useItems(timeline, at);
  // Where the viewer is, updated the moment it moves (before it redraws), so keys pressed quickly in a row
  // (or a held arrow key) each move from the right place.
  const here = useRef(at);
  here.current = at;
  const onGo = (p: Place) => {
    here.current = p;
    go(p);
  };
  const [cache] = useState<InfoCache>(() => new Map());
  useNeighbourInfo(items, cache);
  const [infoAgain, setInfoAgain] = useState(0);
  const info = useItemInfo(at.id, cache, infoAgain);
  const { strip, slide } = useSlide(onGo, items, at);
  const box = useBox(strip);
  // The photo you're on loads first: its neighbours' sharp images only once its own has arrived (their tiny
  // previews at once). The photo opened from the timeline waits a moment before showing its preview, so on a
  // fast connection the sharp image shows directly; one that slid in is already there.
  const [ready, setReady] = useState<number | null>(null);
  const opened = useRef(at.id);
  const touch = useTouch();
  const idle = useIdle(2000);
  const [infoOpen, setInfoOpen] = useInfoOpen(touch);
  // why a change asked for here didn't happen ("Couldn't delete …"), until it moves on
  const [problem, setProblem] = useState<string | null>(null);
  // biome-ignore lint/correctness/useExhaustiveDependencies: cleared on moving to another item
  useEffect(() => setProblem(null), [at.id]);
  // The viewer takes the focus (so keys never reach the timeline under it) and gives it back on closing.
  const root = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const before = document.activeElement as HTMLElement | null;
    root.current?.focus();
    return () => before?.focus?.({ preventScroll: true }); // (the timeline then shows the last photo seen)
  }, []);
  const c = items.current;
  const video = c?.kind === "v";
  const faces = useFaces(at.id, !c || video, version);
  const [facesOn, toggleFaces] = useFacesShown();
  const [picked, setPicked] = useState<Face | null>(null);
  const sharpOk = !!c && (ready === c.id || c.kind === "v");
  const mine = info?.id === c?.id ? info : null;
  const rotate = async () => {
    // a quarter turn clockwise; then its new size and pictures (the timeline gives its new fingerprint)
    const { id, month } = at;
    let done: Rotated;
    try {
      done = await rotateItem(id);
    } catch (e) {
      setProblem(e instanceof Error ? e.message : "The photo couldn't be rotated.");
      return;
    }
    cache.delete(id);
    known.get(cache)?.delete(id);
    setInfoAgain((n) => n + 1);
    if (done.done && done.fingerprint) timeline.patch(month, id, done.fingerprint, done.shape ?? null);
    else timeline.reload(month); // (still queued behind another change: its month, once that's done)
    onChanged?.();
  };
  const rotateKey = useRef(() => {});
  rotateKey.current = () => {
    if (mine?.canRotate) void rotate();
  };
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey || e.altKey || (e.key !== "r" && e.key !== "R")) return;
      if (e.target instanceof Element && e.target.closest(KEEP_THEIR_KEYS)) return;
      if (document.querySelector(".ds-dialog__overlay")) return;
      rotateKey.current();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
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
      <div className="hp-strip" ref={strip}>
        <Side place={items.prev} timeline={timeline} box={box} sharpOk={sharpOk} which="prev" />
        {c && c.kind === "v" ? (
          <Swipeable key={c.id} onSwipe={onSwipe} onSlide={slide} onTap={() => touch && setInfoOpen(false)}>
            <VideoPlayer
              src={`/media/${c.id}/video`}
              poster={levelSrc(c, firstLevel(shapeSize(c.shape), screenBox(), false))}
              owner={owner}
              idle={idle}
              offline={mine?.offline}
              onOpenElsewhere={() => openItem(at.id).catch(() => {})}
            />
          </Swipeable>
        ) : (
          c && (
            <Picture
              key={c.id}
              current={c}
              info={mine}
              onSwipe={onSwipe}
              onSlide={slide}
              delay={c.id === opened.current ? 120 : 0}
              onSharp={() => setReady(c.id)}
              onTap={() => touch && setInfoOpen(false)}
              overlay={facesOn && faces.length > 0 ? <FaceBoxes faces={faces} onPick={setPicked} /> : undefined}
            />
          )
        )}
        <Side place={items.next} timeline={timeline} box={box} sharpOk={sharpOk} which="next" />
      </div>
      <ViewerChrome
        touch={touch}
        idle={idle}
        infoOpen={infoOpen}
        owner={owner}
        info={info}
        onBack={onClose}
        onToggleInfo={() => setInfoOpen((o) => !o)}
        faces={faces}
        onToggleFaces={c && !video ? toggleFaces : null}
        onPerson={(id) => onPerson?.(id)}
        onOpenElsewhere={() => openItem(at.id).catch(() => {})}
        onShowInFolder={() => showItem(at.id).catch(() => {})}
        onRotate={() => void rotate()}
        onDelete={async () => {
          // to the Trash; then the next photo (the one before at the end; none left: back to the timeline)
          const to = items.next ?? items.prev;
          try {
            await deleteItem(at.id);
          } catch (e) {
            setProblem(e instanceof Error ? e.message : "The photo couldn't be deleted.");
            return; // it stays, and says why
          }
          if (to) onGo(to);
          else onClose();
          timeline.refresh();
          onChanged?.();
        }}
      />
      {problem && <p className="hp-viewer__note">{problem}</p>}
      {picked && (
        <FaceDialog
          key={picked.id}
          face={picked}
          version={version}
          onClose={() => setPicked(null)}
          onChange={(done) => void onPeopleChange?.(done)}
          onPerson={(id) => onPerson?.(id)}
        />
      )}
      <ViewerKeys places={() => neighbours(timeline, here.current)} onGo={onGo} onClose={onClose} />
    </div>
  );
}

type PictureProps = {
  current: Current;
  info: ItemInfo | null;
  onSwipe: (dir: "next" | "prev" | "up" | "down") => void;
  onSlide: Slide;
  delay: number;
  onSharp: () => void;
  onTap: () => void;
  overlay?: React.ReactNode;
};

/** A neighbour beside the photo, off screen until a slide brings it in: drawn exactly as the stage will draw
 * it (its shape fitted in the same box), its preview at once, its sharp image once the photo's own is in. */
function Side({
  place,
  timeline,
  box,
  sharpOk,
  which,
}: {
  place: Place | null;
  timeline: Timeline;
  box: Size;
  sharpOk: boolean;
  which: "prev" | "next";
}) {
  const list = place ? timeline.items(place.month) : undefined;
  const i = place && list ? list.ids.indexOf(place.id) : -1;
  if (!place || !list || i < 0) return null;
  const it = { id: place.id, fingerprint: list.fingerprints[i]! };
  const video = list.kinds[i] === "v";
  const size = shapeSize([list.shapes?.[2 * i] ?? 4, list.shapes?.[2 * i + 1] ?? 3]);
  const k = fitScale(size, box);
  const [w, h] = [size.w * k, size.h * k];
  return (
    <div className={`hp-strip__side is-${which}`} aria-hidden="true">
      <div className="hp-strip__frame" style={{ left: (box.w - w) / 2, top: (box.h - h) / 2, width: w, height: h }}>
        {/* keyed: a new neighbour is a new image, never the one before it showing until it arrives */}
        <Photo
          key={it.id}
          preview={previewSrc(it)}
          sharp={sharpOk ? levelSrc(it, firstLevel(size, box, !video)) : undefined}
          priority="low"
          delay={0}
          alt=""
        />
      </div>
    </div>
  );
}

function Picture({ current, info, onSwipe, onSlide, delay, onSharp, onTap, overlay }: PictureProps) {
  const [broken, setBroken] = useState(false);
  const video = current.kind === "v";
  const offline = !!info?.offline;
  // its own pixels once its info says; until then (or unplugged) its shape at a camera's size
  const size = info?.dimensions ? { w: info.dimensions[0], h: info.dimensions[1] } : shapeSize(current.shape);
  const note = offline
    ? `This ${video ? "video" : "photo"}'s drive is unplugged.`
    : broken
      ? "This photo can't be shown."
      : null;
  return (
    <>
      <Stage
        size={size}
        // unplugged: only what was made before can come (the 2,048 size, kept from earlier visits)
        src={(level) => levelSrc(current, offline ? 2048 : level)}
        preview={previewSrc(current)}
        canFull={!video && !offline}
        delay={delay}
        alt={video ? "Video" : "Photo"}
        onSwipe={onSwipe}
        onSlide={onSlide}
        onError={() => setBroken(true)}
        onSharp={onSharp}
        onTap={onTap}
        overlay={overlay}
      />
      {note && <p className="hp-viewer__note">{note}</p>}
    </>
  );
}

/** Swipes over a video (it doesn't zoom): sideways slides, up shows the info, down closes. */
function Swipeable({
  onSwipe,
  onSlide,
  onTap,
  children,
}: {
  onSwipe: (dir: "next" | "prev" | "up" | "down") => void;
  onSlide: Slide;
  onTap?: () => void; // (it also plays or pauses: the video's own click)
  children: React.ReactNode;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const axis = useRef<"x" | "y" | null>(null);
  useGesture(
    {
      onDrag: ({ movement: [mx, my], velocity: [vx], direction: [wx], first, last, tap, event }) => {
        if (first) axis.current = null;
        if (tap) return onTap?.();
        if ((event.target as Element | null)?.closest?.(".hp-video__controls")) return; // a scrub, not a swipe
        if (!axis.current && Math.hypot(mx, my) > 8) axis.current = Math.abs(mx) > Math.abs(my) ? "x" : "y";
        if (axis.current === "x") return onSlide(mx, !!last, vx * wx);
        if (!last) return;
        const outcome = dragOutcome([mx, my], 1);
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
