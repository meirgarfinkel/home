// SPDX-License-Identifier: Apache-2.0
// A round icon-only button. Its label is required and is its accessible name. Squishes when pressed.
import type { ReactNode } from "react";
import { Button as RACButton, type ButtonProps as RACButtonProps } from "react-aria-components";
import { buzz } from "../haptics.ts";
import { classes, type ForcedState, forceStateClass } from "./forceState.ts";
import "./pebble.css";

export type PebbleProps = Omit<RACButtonProps, "className" | "children" | "aria-label"> & {
  label: string;
  icon: ReactNode;
  forceState?: ForcedState;
};

export function Pebble({ label, icon, forceState, ...props }: PebbleProps) {
  return (
    <RACButton
      {...props}
      aria-label={label}
      onPressStart={(e) => {
        buzz();
        props.onPressStart?.(e);
      }}
      isDisabled={props.isDisabled || forceState === "disabled"}
      className={classes("ds-pebble", forceStateClass(forceState))}
    >
      {icon}
    </RACButton>
  );
}
