// SPDX-License-Identifier: AGPL-3.0-or-later
// Who's in the photo (the old homepix's viewer, its N key): a box on each face, with their name under it, or
// "Who is this?" for a face not named yet. Drawn in the photo's own coordinates, inside the Stage's layer, so
// the boxes follow zoom and pan; their lines and words are scaled back to stay their size on screen.
import type { Face } from "../api.ts";

const pct = (v: number) => `${v * 100}%`;

export function FaceBoxes({ faces, onPick }: { faces: Face[]; onPick: (face: Face) => void }) {
  return (
    <>
      {faces.map((f) => {
        const label = f.name ?? "Who is this?";
        return (
          <button
            key={f.id}
            type="button"
            className={f.name ? "hp-facebox" : "hp-facebox is-unnamed"}
            style={{ left: pct(f.x), top: pct(f.y), width: pct(f.w), height: pct(f.h) }}
            aria-label={label}
            data-stage-tap
            onClick={(e) => {
              e.stopPropagation();
              onPick(f);
            }}
            onDoubleClick={(e) => e.stopPropagation()} // (a box's double-click isn't the photo's zoom)
          >
            <span className="hp-facebox__label" aria-hidden="true">
              {label}
            </span>
          </button>
        );
      })}
    </>
  );
}
