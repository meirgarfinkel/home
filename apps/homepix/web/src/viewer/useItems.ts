// SPDX-License-Identifier: AGPL-3.0-or-later
// Walking through the library in timeline order, for the viewer: the current item, the previous and next
// ones (across months), and the library's first and last. Built from the timeline's month lists; the months
// next to the current one are asked for ahead, so moving is instant.
import { useEffect } from "react";
import type { useTimeline } from "../timeline/useTimeline.ts";

export type Place = { id: number; month: string };
export type Current = Place & { kind: string; fingerprint: string; duration?: number; shape: [number, number] };

type Timeline = ReturnType<typeof useTimeline>;

export type Neighbours = {
  current: Current | null;
  prev: Place | null;
  next: Place | null;
  first: Place | null;
  last: Place | null;
};

/** Where the previous, next, first and last items are from `at`, with what's loaded now. A plain function, so
 * a key pressed before the viewer has redrawn still moves from the right place. */
export function neighbours(timeline: Timeline, at: Place): Neighbours {
  const months = timeline.data?.months ?? [];
  const mi = months.findIndex((m) => m.month === at.month);
  const newer = mi > 0 ? months[mi - 1]!.month : null;
  const older = mi >= 0 && mi + 1 < months.length ? months[mi + 1]!.month : null;
  const edge = (month: string | null, which: "first" | "last"): Place | null => {
    const list = month ? timeline.items(month) : undefined;
    if (!month || !list?.ids.length) return null;
    return { id: which === "first" ? list.ids[0]! : list.ids.at(-1)!, month };
  };

  const here = timeline.items(at.month);
  const idx = here ? here.ids.indexOf(at.id) : -1;
  const current: Current | null =
    here && idx >= 0
      ? {
          ...at,
          kind: here.kinds[idx]!,
          fingerprint: here.fingerprints[idx]!,
          shape: [here.shapes?.[2 * idx] ?? 4, here.shapes?.[2 * idx + 1] ?? 3],
          duration: here.durations[String(at.id)],
        }
      : null;
  let prev: Place | null = null;
  let next: Place | null = null;
  if (here && idx >= 0) {
    prev = idx > 0 ? { id: here.ids[idx - 1]!, month: at.month } : edge(newer, "last");
    next = idx + 1 < here.ids.length ? { id: here.ids[idx + 1]!, month: at.month } : edge(older, "first");
  }
  return {
    current,
    prev,
    next,
    first: edge(months[0]?.month ?? null, "first"),
    last: edge(months.at(-1)?.month ?? null, "last"),
  };
}

export function useItems(timeline: Timeline, at: Place): Neighbours {
  const months = timeline.data?.months ?? [];
  const mi = months.findIndex((m) => m.month === at.month);
  const wantKey = [
    at.month,
    mi > 0 ? months[mi - 1]!.month : null,
    mi >= 0 && mi + 1 < months.length ? months[mi + 1]!.month : null,
    months[0]?.month ?? null,
    months.at(-1)?.month ?? null,
  ]
    .filter(Boolean)
    .join(",");
  useEffect(() => {
    if (wantKey) timeline.want(wantKey.split(","));
  }, [wantKey, timeline.want]);
  return neighbours(timeline, at);
}
