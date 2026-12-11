// SPDX-License-Identifier: AGPL-3.0-or-later
// The timeline's data: the months and counts (polled, often while indexing), and each month's items, fetched
// when its rows come near the screen and kept in a small cache. A poll that brings the same months keeps the
// same list, so nothing re-lays out; a month whose count changed keeps showing its old items until the new
// ones arrive.
import { useCallback, useEffect, useRef, useState } from "react";
import { getMonth, getTimeline, type MonthCount, type MonthItems, type TimelineData } from "../api.ts";

const KEEP = 24;
const POLL_INDEXING = 2000;
const POLL_IDLE = 15000;

function sameMonths(a: MonthCount[], b: MonthCount[]): boolean {
  return a.length === b.length && a.every((m, i) => m.month === b[i]!.month && m.count === b[i]!.count);
}

export function useTimeline() {
  const [data, setData] = useState<TimelineData | null>(null);
  const [, setVersion] = useState(0);
  const cache = useRef(new Map<string, MonthItems>());
  const stale = useRef(new Set<string>());
  const asking = useRef(new Set<string>());
  const counts = useRef(new Map<string, number>());
  const dataRef = useRef(data);
  dataRef.current = data;

  const refresh = useCallback(async () => {
    try {
      const next = await getTimeline();
      counts.current = new Map(next.months.map((m) => [m.month, m.count]));
      for (const [month, items] of cache.current) {
        if (counts.current.get(month) !== items.ids.length) stale.current.add(month);
      }
      setData((prev) => (prev && sameMonths(prev.months, next.months) ? { ...next, months: prev.months } : next));
    } catch {
      // the next poll tries again
    }
  }, []);

  useEffect(() => {
    let live = true;
    let timer: ReturnType<typeof setTimeout>;
    const tick = async () => {
      await refresh();
      const busy = dataRef.current?.status.state === "indexing";
      if (live) timer = setTimeout(tick, busy ? POLL_INDEXING : POLL_IDLE);
    };
    tick();
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [refresh]);

  const want = useCallback((months: string[]) => {
    for (const month of months) {
      const have = cache.current.get(month);
      if (have) {
        cache.current.delete(month); // most recently wanted last
        cache.current.set(month, have);
        if (!stale.current.has(month)) continue;
      }
      if (asking.current.has(month) || !counts.current.has(month)) continue;
      asking.current.add(month);
      getMonth(month)
        .then((items) => {
          cache.current.set(month, items);
          stale.current.delete(month);
          while (cache.current.size > KEEP) cache.current.delete(cache.current.keys().next().value!);
          setVersion((v) => v + 1);
        })
        .catch(() => {})
        .finally(() => asking.current.delete(month));
    }
  }, []);

  // one photo's new fingerprint and shape (a rotated photo), swapped in where it's shown: nothing asked again
  const patch = useCallback((month: string, id: number, fingerprint: string, shape: [number, number] | null) => {
    const have = cache.current.get(month);
    if (!have) return;
    const next = patched(have, id, fingerprint, shape);
    if (next === have) return;
    cache.current.set(month, next);
    setVersion((v) => v + 1);
  }, []);

  // a month asked again though its count is the same (a rotate the server hadn't finished when it answered)
  const reload = useCallback(
    (month: string) => {
      if (!cache.current.has(month)) return;
      stale.current.add(month);
      want([month]);
    },
    [want],
  );

  const items = useCallback((month: string) => cache.current.get(month), []);
  return { data, items, want, refresh, reload, patch };
}

/** The list with one photo's fingerprint and shape replaced (the same list when it isn't in it). */
export function patched(list: MonthItems, id: number, fingerprint: string, shape: [number, number] | null): MonthItems {
  const i = list.ids.indexOf(id);
  if (i < 0) return list;
  const fingerprints = list.fingerprints.slice();
  fingerprints[i] = fingerprint;
  let shapes = list.shapes;
  if (shape && shapes) {
    shapes = shapes.slice();
    shapes[2 * i] = shape[0];
    shapes[2 * i + 1] = shape[1];
  }
  return { ...list, fingerprints, shapes };
}
