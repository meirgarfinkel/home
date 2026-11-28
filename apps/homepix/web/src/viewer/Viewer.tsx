// SPDX-License-Identifier: AGPL-3.0-or-later
// The viewer (PIX-2.8): one item over the timeline, on black. The thumbnail shows at once, then the screen
// image; the neighbours' screen images are loaded ahead so moving is instant.
import { useEffect, useState } from "react";
import type { useTimeline } from "../timeline/useTimeline.ts";
import { type Current, type Place, useItems } from "./useItems.ts";
import "./viewer.css";

type Timeline = ReturnType<typeof useTimeline>;

export const screenSrc = (c: { id: number; fingerprint: string }) => `/media/${c.id}/screen/${c.fingerprint}`;

type KeyProps = {
  kind: string;
  prev: Place | null;
  next: Place | null;
  first: Place | null;
  last: Place | null;
  onGo: (place: Place) => void;
  onClose: () => void;
};

/** The viewer's keys for moving and closing (zoom, info and video keys live with those parts). */
export function ViewerKeys({ kind, prev, next, first, last, onGo, onClose }: KeyProps) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const to = (p: Place | null) => {
        e.preventDefault();
        if (p) onGo(p);
      };
      switch (e.key) {
        case "ArrowRight":
        case "PageDown":
          return to(next);
        case "ArrowLeft":
        case "PageUp":
          return to(prev);
        case " ":
          if (kind !== "v") to(next); // on a video, Space plays and pauses
          return;
        case "Home":
          return to(first);
        case "End":
          return to(last);
        case "Escape":
          e.preventDefault();
          onClose();
          return;
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [kind, prev, next, first, last, onGo, onClose]);
  return null;
}

function usePreload(items: { prev: Place | null; next: Place | null }, timeline: Timeline) {
  useEffect(() => {
    for (const p of [items.next, items.prev]) {
      if (!p) continue;
      const list = timeline.items(p.month);
      const i = list?.ids.indexOf(p.id) ?? -1;
      if (list && i >= 0) new Image().src = screenSrc({ id: p.id, fingerprint: list.fingerprints[i]! });
    }
  }, [items.next, items.prev, timeline]);
}

type Props = {
  timeline: Timeline;
  at: Place;
  thumbs: { format: string; sizes: number[] };
  onGo: (place: Place) => void;
  onClose: () => void;
};

export function Viewer({ timeline, at, thumbs, onGo, onClose }: Props) {
  const items = useItems(timeline, at);
  usePreload(items, timeline);
  const c = items.current;
  return (
    <div className="hp-viewer" role="dialog" aria-label="Photo">
      {c && <Picture current={c} thumbs={thumbs} />}
      <ViewerKeys
        kind={c?.kind ?? "p"}
        prev={items.prev}
        next={items.next}
        first={items.first}
        last={items.last}
        onGo={onGo}
        onClose={onClose}
      />
    </div>
  );
}

function Picture({ current, thumbs }: { current: Current; thumbs: { format: string; sizes: number[] } }) {
  const thumb = `/thumbs/${current.fingerprint}-${thumbs.sizes.at(-1)}.${thumbs.format}`;
  const src = screenSrc(current);
  const [shown, setShown] = useState<string | null>(null);
  return (
    <div className="hp-viewer__stage">
      {shown !== src && <img className="hp-viewer__thumb" src={thumb} alt="" />}
      <img
        key={src}
        className="hp-viewer__photo"
        src={src}
        alt={current.kind === "v" ? "Video" : "Photo"}
        onLoad={() => setShown(src)}
      />
    </div>
  );
}
