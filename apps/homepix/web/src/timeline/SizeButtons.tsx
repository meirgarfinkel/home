// SPDX-License-Identifier: AGPL-3.0-or-later
// − and + for the grid size (the owner's choice: one step per press). Icon-only pebbles: their names are for
// screen readers, with no hover tooltips.
import { Pebble } from "@home/design";
import { Minus, Plus } from "lucide-react";
import { STEPS } from "./layout.ts";
import { step } from "./useCols.ts";

export function SizeButtons({ cols, onChange }: { cols: number; onChange: (cols: number) => void }) {
  return (
    <span className="hp-sizes">
      <Pebble
        label="Smaller tiles"
        icon={<Minus />}
        isDisabled={cols === STEPS[0]}
        onPress={() => onChange(step(cols, false))}
      />
      <Pebble
        label="Bigger tiles"
        icon={<Plus />}
        isDisabled={cols === STEPS.at(-1)}
        onPress={() => onChange(step(cols, true))}
      />
    </span>
  );
}
