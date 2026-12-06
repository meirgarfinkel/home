// SPDX-License-Identifier: AGPL-3.0-or-later
// Faces as square tiles to tick (the old homepix's face grid): a tap ticks or unticks, nothing is ticked to start
// with; a double-click, or a long press on a phone, opens the face's photo.
import { useRef } from "react";
import type { Face } from "../api.ts";
import { FacePicture } from "./PeoplePage.tsx";

const LONG_PRESS = 550; // ms

type Props = {
  faces: Face[];
  ticked: Set<number>;
  onToggle: (id: number) => void;
  onOpen?: (face: Face) => void;
  empty?: string;
};

export function FaceGrid({ faces, ticked, onToggle, onOpen, empty }: Props) {
  const press = useRef<{ timer: number; opened: boolean } | null>(null);
  const cancel = () => {
    if (press.current) window.clearTimeout(press.current.timer);
  };
  if (!faces.length) return empty ? <p className="hp-people-note">{empty}</p> : null;
  return (
    <div className="hp-face-grid">
      {faces.map((f, i) => (
        <button
          key={f.id}
          type="button"
          className={ticked.has(f.id) ? "hp-face-tile hp-face-tile--ticked" : "hp-face-tile"}
          aria-label={`Face ${i + 1}`}
          aria-pressed={ticked.has(f.id)}
          onClick={() => {
            if (press.current?.opened) return; // (a long press opened its photo)
            onToggle(f.id);
          }}
          onDoubleClick={() => onOpen?.(f)}
          onPointerDown={(e) => {
            cancel();
            if (e.pointerType !== "touch" || !onOpen) {
              press.current = null;
              return;
            }
            const p = { opened: false, timer: 0 };
            p.timer = window.setTimeout(() => {
              p.opened = true;
              onOpen(f);
            }, LONG_PRESS);
            press.current = p;
          }}
          onPointerUp={cancel}
          onPointerMove={(e) => e.pointerType === "touch" && Math.abs(e.movementY) > 4 && cancel()}
          onPointerCancel={cancel}
          onContextMenu={(e) => press.current && e.preventDefault()} // (a long press on a phone)
        >
          <FacePicture id={f.id} />
          {ticked.has(f.id) && (
            <span className="hp-face-tick" aria-hidden>
              ✓
            </span>
          )}
        </button>
      ))}
    </div>
  );
}

/** Ticking: a set of face ids, and a way to tick or untick one. */
export function toggled(set: Set<number>, id: number): Set<number> {
  const next = new Set(set);
  if (next.has(id)) next.delete(id);
  else next.add(id);
  return next;
}
