// SPDX-License-Identifier: AGPL-3.0-or-later
// A search's results in the timeline's shape (useTimeline's): each group is a "month", so the timeline's grid
// shows them and the viewer walks them, across groups, as it does the timeline.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { type MonthItems, type SearchResult, search, type TimelineData } from "../api.ts";

export function useSearch(q: string | null, thumbs: TimelineData["thumbs"] | undefined) {
  const [result, setResult] = useState<SearchResult | null>(null);
  const [failed, setFailed] = useState(false);
  const asked = useRef<string | null>(null); // the search being shown: an answer to any other is too late
  const refresh = useCallback(async () => {
    if (!q) return;
    asked.current = q;
    setFailed(false);
    try {
      const answer = await search(q);
      if (asked.current === q) setResult(answer);
    } catch {
      if (asked.current === q) setFailed(true);
    }
  }, [q]);
  useEffect(() => {
    setResult(null);
    refresh();
  }, [refresh]);
  const data = useMemo<TimelineData | null>(
    () =>
      result && thumbs
        ? {
            months: result.groups.map((g) => ({ month: g.key, count: g.ids.length })),
            status: { state: "idle", done: 0, total: 0, scanning: null, offline: [], unreadable: 0, message: null },
            thumbs,
          }
        : null,
    [result, thumbs],
  );
  const byKey = useMemo(() => new Map((result?.groups ?? []).map((g) => [g.key, g as MonthItems])), [result]);
  const items = useCallback((key: string) => byKey.get(key), [byKey]);
  const want = useCallback((_keys: string[]) => {}, []); // (every group comes with the result)
  return { data, items, want, refresh, result, failed };
}

/** A group's heading: its own title, or the month's name for a month; the clear matches have none. */
export function groupTitle(result: SearchResult | null, key: string): string | null {
  return result?.groups.find((g) => g.key === key)?.title ?? null;
}
