// SPDX-License-Identifier: Apache-2.0
// A choice of one view out of a few (Timeline / Folders / People): raised segments in a well.
import { ToggleButton, ToggleButtonGroup } from "react-aria-components";
import "./segmented.css";

export type SegmentedControlProps<T extends string> = {
  label: string;
  options: { id: T; label: string }[];
  selected: T;
  onChange: (id: T) => void;
};

export function SegmentedControl<T extends string>({ label, options, selected, onChange }: SegmentedControlProps<T>) {
  return (
    <ToggleButtonGroup
      aria-label={label}
      className="ds-segmented"
      selectionMode="single"
      disallowEmptySelection
      selectedKeys={[selected]}
      onSelectionChange={(keys) => {
        const [id] = [...keys];
        if (id !== undefined && id !== selected) onChange(id as T);
      }}
    >
      {options.map((o) => (
        <ToggleButton key={o.id} id={o.id} className="ds-segmented__option">
          {o.label}
        </ToggleButton>
      ))}
    </ToggleButtonGroup>
  );
}
