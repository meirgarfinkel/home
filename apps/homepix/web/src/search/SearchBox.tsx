// SPDX-License-Identifier: AGPL-3.0-or-later
// The search box in the bar (the search design). On the computer, a field; on a phone, a search icon (named for
// screen readers, no tooltip) that opens the field. Enter searches.
import { SearchField } from "@home/design";
import { Search } from "lucide-react";
import { useEffect, useState } from "react";
import "./search.css";

type Props = {
  touch: boolean;
  value: string;
  onSearch: (q: string) => void;
  onOpen?: (open: boolean) => void;
  onEmpty?: () => void; // the words cleared or erased: back to the whole library
};

export function SearchBox({ touch, value, onSearch, onOpen, onEmpty }: Props) {
  const [text, setText] = useState(value);
  const [open, setOpen] = useState(!touch || value !== "");
  useEffect(() => onOpen?.(open), [open, onOpen]); // (on a phone, the open field takes − and +'s place)
  useEffect(() => {
    setText(value);
    if (value) setOpen(true);
  }, [value]);
  if (!open) {
    return (
      <button type="button" className="hp-search-icon" aria-label="Search" onClick={() => setOpen(true)}>
        <Search aria-hidden="true" />
      </button>
    );
  }
  return (
    <div className="hp-searchbox">
      <SearchField
        label="Search"
        placeholder="People, dates, things"
        value={text}
        onChange={(t) => {
          setText(t);
          if (!t.trim()) onEmpty?.();
        }}
        autoFocus={touch && value === ""}
        onSubmit={(q) => q.trim() && onSearch(q.trim())}
        onClear={() => {
          if (touch) setOpen(false);
          onEmpty?.();
        }}
        onBlur={() => touch && !text.trim() && !value && setOpen(false)} // (left empty: the icon again, − and + back)
      />
    </div>
  );
}
