// SPDX-License-Identifier: AGPL-3.0-or-later
// Walking through the library in timeline order, for the viewer: the current item, the previous and next
// ones (across months), and the library's first and last. Built from the timeline's month lists; the months
// next to the current one are asked for ahead, so moving is instant.
import { useEffect } from "react";
import type { useTimeline } from "../timeline/useTimeline.ts";

export type Place = { id: number; month: string };
export type Current = Place & { kind: string; fingerprint: string; duration?: number };

type Timeline = ReturnType<typeof useTimeline>;

export function useItems(timeline: Timeline, at: Place) {
  const months = timeline.data?.months ?? [];
  const mi = months.findIndex((m) => m.month === at.month);
  const newer = mi > 0 ? months[mi - 1]!.month : null;
  const older = mi >= 0 && mi + 1 < months.length ? months[mi + 1]!.month : null;
  const firstMonth = months[0]?.month ?? null;
  const lastMonth = months.at(-1)?.month ?? null;

  const wantKey = [at.month, newer, older, firstMonth, lastMonth].filter(Boolean).join(",");
  useEffect(() => {
    if (wantKey) timeline.want(wantKey.split(","));
  }, [wantKey, timeline.want]);

  const here = timeline.items(at.month);
  const idx = here ? here.ids.indexOf(at.id) : -1;
  const current: Current | null =
    here && idx >= 0
      ? {
          ...at,
          kind: here.kinds[idx]!,
          fingerprint: here.fingerprints[idx]!,
          duration: here.durations[String(at.id)],
        }
      : null;

  const edge = (month: string | null, which: "first" | "last"): Place | null => {
    const list = month ? timeline.items(month) : undefined;
    if (!month || !list?.ids.length) return null;
    return { id: which === "first" ? list.ids[0]! : list.ids.at(-1)!, month };
  };

  let prev: Place | null = null;
  let next: Place | null = null;
  if (here && idx >= 0) {
    prev = idx > 0 ? { id: here.ids[idx - 1]!, month: at.month } : edge(newer, "last");
    next = idx + 1 < here.ids.length ? { id: here.ids[idx + 1]!, month: at.month } : edge(older, "first");
  }
  return { current, prev, next, first: edge(firstMonth, "first"), last: edge(lastMonth, "last") };
}
