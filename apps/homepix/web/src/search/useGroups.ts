// SPDX-License-Identifier: AGPL-3.0-or-later
// Groups of photos in the timeline's shape (useTimeline's): each group is a "month", so the timeline's grid shows
// them and the viewer walks them, across groups, as it does the timeline. A search's results, or someone's photos.

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { MonthItems, SearchGroup, TimelineData } from "../api.ts";
import { patched } from "../timeline/useTimeline.ts";

export function useGroups<R extends { groups: SearchGroup[] }>(
  key: string | null,
  load: (key: string) => Promise<R>,
  thumbs: TimelineData["thumbs"] | undefined,
) {
  const [result, setResult] = useState<R | null>(null);
  const [failed, setFailed] = useState(false);
  const asked = useRef<string | null>(null); // the groups being shown: an answer for any other is too late
  const loader = useRef(load);
  loader.current = load;
  const refresh = useCallback(async () => {
    if (!key) return;
    asked.current = key;
    setFailed(false);
    try {
      const answer = await loader.current(key);
      if (asked.current === key) setResult(answer);
    } catch {
      if (asked.current === key) setFailed(true);
    }
  }, [key]);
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
  const items = useCallback((k: string) => byKey.get(k), [byKey]);
  const want = useCallback((_keys: string[]) => {}, []); // (every group comes with the result)
  const reload = useCallback((_key: string) => void refresh(), [refresh]); // (the whole result, asked again)
  const patch = useCallback((key: string, id: number, fingerprint: string, shape: [number, number] | null) => {
    setResult((r) =>
      r
        ? {
            ...r,
            groups: r.groups.map((g) =>
              g.key === key ? { ...g, ...patched(g as MonthItems, id, fingerprint, shape) } : g,
            ),
          }
        : r,
    );
  }, []);
  return { data, items, want, refresh, reload, patch, result, failed };
}
