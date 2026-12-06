// SPDX-License-Identifier: AGPL-3.0-or-later
// A search's results in the timeline's shape (useTimeline's): each group is a "month", so the timeline's grid
// shows them and the viewer walks them, across groups, as it does the timeline.
import { type SearchResult, search, type TimelineData } from "../api.ts";
import { useGroups } from "./useGroups.ts";

export function useSearch(q: string | null, thumbs: TimelineData["thumbs"] | undefined) {
  return useGroups(q, search, thumbs);
}

/** A group's heading: its own title, or the month's name for a month; the clear matches have none. */
export function groupTitle(result: SearchResult | null, key: string): string | null {
  return result?.groups.find((g) => g.key === key)?.title ?? null;
}
