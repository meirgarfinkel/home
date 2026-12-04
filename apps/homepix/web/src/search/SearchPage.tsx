// SPDX-License-Identifier: AGPL-3.0-or-later
// A search's results (PIX-2.4, the search design): how the search was read, then the photos in the timeline's
// grid, best matches first (or newest first for names and dates alone), "Possibly related" under its heading.
import { Button } from "@home/design";
import type { Me } from "../api.ts";
import { monthName, number, photos } from "../timeline/format.ts";
import { TimelineView } from "../timeline/Timeline.tsx";
import { groupTitle, type useSearch } from "./useSearch.ts";

type Props = {
  me: Me;
  cols: number;
  found: ReturnType<typeof useSearch>;
  q: string;
  onSearch: (q: string) => void;
  onOpen: (p: { id: number; month: string }) => void;
  covered: boolean;
  reveal: { id: number; month: string } | null;
};

export function SearchPage({ me, cols, found, q, onSearch, onOpen, covered, reveal }: Props) {
  const r = found.result;
  if (found.failed) return <p className="hp-search-note">HomePix isn't answering. Try again in a moment.</p>;
  if (!r) return <p className="hp-search-note">Searching…</p>;
  const left = r.reading.total - r.reading.done;
  const monthly = (key: string) => /^\d{4}-\d{2}$/.test(key);
  return (
    <div className="hp-search-page">
      {r.parts.length > 0 && !r.which.length && (
        <p className="hp-search-line">{[...r.parts, photos(r.total)].join(" · ")}</p>
      )}
      {r.which.map((w) => (
        <div key={w.word} className="hp-search-which">
          <span>Which {w.word.charAt(0).toUpperCase() + w.word.slice(1)}?</span>
          {w.names.map((name) => (
            <Button key={name} onPress={() => onSearch(swap(q, w.word, name))}>
              {name}
            </Button>
          ))}
        </div>
      ))}
      {left > 0 && (
        <p className="hp-search-note hp-muted">
          Still reading {number(left)} of {number(r.reading.total)} photos for search
        </p>
      )}
      {r.problem && <p className="hp-search-note">{r.problem}</p>}
      {r.nothing && <p className="hp-search-note">{r.nothing}</p>}
      {r.total > 0 && (
        <TimelineView
          me={me}
          cols={cols}
          timeline={found}
          onOpen={onOpen}
          covered={covered}
          reveal={reveal}
          heading={(key) => groupTitle(r, key) ?? (monthly(key) ? monthName(key) : null)}
        />
      )}
    </div>
  );
}

/** The search with a first name replaced by the full name tapped. */
function swap(q: string, word: string, name: string): string {
  const escaped = word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return q.replace(new RegExp(`(^|\\s)${escaped}(?=\\s|$|,)`, "i"), (_m, lead: string) => lead + name);
}
