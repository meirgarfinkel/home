// SPDX-License-Identifier: Apache-2.0
// Building blocks for the style page: a section per component, and a specimen with its state as visible text.
import type { ReactNode } from "react";
import type { ForcedState } from "../src/index.ts";

export const STATES: { name: string; force?: ForcedState }[] = [
  { name: "rest" },
  { name: "hover", force: "hovered" },
  { name: "pressed", force: "pressed" },
  { name: "focus", force: "focus-visible" },
  { name: "disabled", force: "disabled" },
];

export function Section({ name, children }: { name: string; children: ReactNode }) {
  const id = name.toLowerCase().replace(/ /g, "-");
  return (
    <section className="sp-section" aria-labelledby={`h-${id}`} data-testid={`section-${id}`}>
      <h2 id={`h-${id}`}>{name}</h2>
      <div className="sp-row">{children}</div>
    </section>
  );
}

export function Specimen({ state, children }: { state: string; children: ReactNode }) {
  return (
    <figure className="sp-specimen">
      <div className="sp-specimen__thing">{children}</div>
      <figcaption>{state}</figcaption>
    </figure>
  );
}

// Plain colour squares standing in for photos: the grid itself has no styling.
const SQUARES = [
  "#c9a27a",
  "#9fb8c9",
  "#d8c28f",
  "#7f9b75",
  "#e0b4a8",
  "#b3b0c9",
  "#a7c4b5",
  "#d6b9a0",
  "#9aa9c7",
  "#cfcf9b",
  "#c49bb0",
  "#8fb3c0",
  "#d9b38c",
  "#a9b98f",
];

export function PhotoStrip() {
  return (
    <div className="sp-photos" data-testid="photo-strip">
      {SQUARES.map((c) => (
        <span key={c} style={{ backgroundColor: c }} />
      ))}
    </div>
  );
}
