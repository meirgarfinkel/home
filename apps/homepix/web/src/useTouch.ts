// SPDX-License-Identifier: AGPL-3.0-or-later
// A touch screen (a phone or tablet): the timeline's scrubber becomes a small handle, and the viewer shows
// only a back arrow, with the info on a swipe up.
import { useEffect, useState } from "react";

export function useTouch(): boolean {
  const query = typeof window.matchMedia === "function" ? window.matchMedia("(pointer: coarse)") : null;
  const [touch, setTouch] = useState(query?.matches ?? false);
  useEffect(() => {
    if (!query) return;
    const change = () => setTouch(query.matches);
    query.addEventListener("change", change);
    return () => query.removeEventListener("change", change);
  }, [query]);
  return touch;
}
