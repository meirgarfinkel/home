// SPDX-License-Identifier: AGPL-3.0-or-later
// Whether the pointer and keyboard have been still for a while: the viewer's bar (and a video's controls)
// fade then, and come back on the next move or key.
import { useEffect, useState } from "react";

export function useIdle(ms = 2000): boolean {
  const [idle, setIdle] = useState(false);
  useEffect(() => {
    let timer = setTimeout(() => setIdle(true), ms);
    const wake = () => {
      setIdle(false);
      clearTimeout(timer);
      timer = setTimeout(() => setIdle(true), ms);
    };
    const events = ["pointermove", "pointerdown", "keydown", "wheel"] as const;
    for (const e of events) window.addEventListener(e, wake, { passive: true });
    return () => {
      clearTimeout(timer);
      for (const e of events) window.removeEventListener(e, wake);
    };
  }, [ms]);
  return idle;
}
