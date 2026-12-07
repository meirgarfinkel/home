// SPDX-License-Identifier: AGPL-3.0-or-later
// Faces as square tiles to tick (the old homepix's face grid): a tap ticks or unticks, nothing is ticked to start
// with; a double-click, or a long press on a phone, opens the face's photo.
import type { Face } from "../api.ts";
import { TickGrid } from "../TickGrid.tsx";
import { FacePicture } from "./PeoplePage.tsx";

export { toggled } from "../TickGrid.tsx";

type Props = {
  faces: Face[];
  ticked: Set<number>;
  onToggle: (id: number, shift: boolean) => void;
  onOpen?: (face: Face) => void;
  empty?: string;
};

export function FaceGrid({ faces, ticked, onToggle, onOpen, empty }: Props) {
  if (!faces.length) return empty ? <p className="hp-people-note">{empty}</p> : null;
  return (
    <TickGrid
      items={faces}
      ticked={ticked}
      onToggle={onToggle}
      onOpen={onOpen}
      label={(_, i) => `Face ${i + 1}`}
      picture={(f) => <FacePicture id={f.id} />}
    />
  );
}
