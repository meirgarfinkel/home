// SPDX-License-Identifier: Apache-2.0
// A checkbox for lists and settings: a small well; checked fills with the accent and shows a fine check.
import type { ReactNode } from "react";
import { Check } from "lucide-react";
import { Checkbox as RACCheckbox, type CheckboxProps as RACCheckboxProps } from "react-aria-components";
import { classes, forceStateClass, type ForcedState } from "./forceState.ts";
import "./checkbox.css";

export type CheckboxProps = Omit<RACCheckboxProps, "className" | "children"> & {
  children?: ReactNode;
  forceState?: ForcedState;
};

export function Checkbox({ children, forceState, ...props }: CheckboxProps) {
  return (
    <RACCheckbox
      {...props}
      isDisabled={props.isDisabled || forceState === "disabled"}
      className={classes("ds-checkbox", forceStateClass(forceState))}
    >
      <span className="ds-checkbox__box" aria-hidden="true">
        <Check />
      </span>
      {children}
    </RACCheckbox>
  );
}
