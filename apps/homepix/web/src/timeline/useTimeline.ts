// SPDX-License-Identifier: AGPL-3.0-or-later
// The timeline's data: the months and counts (polled, often while indexing), and each month's items, fetched
// when its rows come near the screen and kept in a small cache.
import { useCallback, useEffect, useRef, useState } from "react";
import { getMonth, getTimeline, type MonthItems, type TimelineData } from "../api.ts";

const KEEP = 24;
const POLL_INDEXING = 2000;
const POLL_IDLE = 15000;

export function useTimeline() {
  const [data, setData] = useState<TimelineData | null>(null);
  const [, setVersion] = useState(0);
  const cache = useRef(new Map<string, MonthItems>());
  const asking = useRef(new Set<string>());
  const counts = useRef(new Map<string, number>());
  const dataRef = useRef(data);
  dataRef.current = data;

  const refresh = useCallback(async () => {
    try {
      const next = await getTimeline();
      counts.current = new Map(next.months.map((m) => [m.month, m.count]));
      for (const [month, items] of cache.current) {
        if (counts.current.get(month) !== items.ids.length) cache.current.delete(month); // changed: fetch again
      }
      setData(next);
    } catch {
      // the next poll tries again
    }
  }, []);

  useEffect(() => {
    let live = true;
    let timer: ReturnType<typeof setTimeout>;
    const tick = async () => {
      await refresh();
      if (live) timer = setTimeout(tick, dataRef.current?.status.state === "indexing" ? POLL_INDEXING : POLL_IDLE);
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
        continue;
      }
      if (asking.current.has(month) || !counts.current.has(month)) continue;
      asking.current.add(month);
      getMonth(month)
        .then((items) => {
          cache.current.set(month, items);
          while (cache.current.size > KEEP) cache.current.delete(cache.current.keys().next().value!);
          setVersion((v) => v + 1);
        })
        .catch(() => {})
        .finally(() => asking.current.delete(month));
    }
  }, []);

  const items = useCallback((month: string) => cache.current.get(month), []);
  return { data, items, want, refresh };
}
