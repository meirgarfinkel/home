// SPDX-License-Identifier: Apache-2.0
// The one-line status: short text and a thin bar under it. Without a value it's indeterminate.
import { ProgressBar } from "react-aria-components";
import "./progress.css";

export type ProgressLineProps = { label: string; value?: number; maxValue?: number };

export function ProgressLine({ label, value, maxValue = 100 }: ProgressLineProps) {
  return (
    <ProgressBar
      className="ds-progress"
      aria-label={label}
      value={value}
      maxValue={maxValue}
      isIndeterminate={value === undefined}
    >
      {({ percentage, isIndeterminate }) => (
        <>
          <span className="ds-progress__label">{label}</span>
          <span className="ds-progress__track">
            <span
              className={isIndeterminate ? "ds-progress__fill ds-progress__fill--indeterminate" : "ds-progress__fill"}
              style={isIndeterminate ? undefined : { width: `${percentage}%` }}
            />
          </span>
        </>
      )}
    </ProgressBar>
  );
}
