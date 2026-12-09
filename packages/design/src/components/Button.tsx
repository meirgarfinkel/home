// SPDX-License-Identifier: Apache-2.0
// A text button (plain or primary), optionally with an icon before its label. Pressed straight in.
import type { ReactNode } from "react";
import { Button as RACButton, type ButtonProps as RACButtonProps } from "react-aria-components";
import { buzz } from "../haptics.ts";
import { classes, type ForcedState, forceStateClass } from "./forceState.ts";
import "./button.css";

export type ButtonProps = Omit<RACButtonProps, "className" | "children"> & {
  children?: ReactNode;
  variant?: "plain" | "primary";
  icon?: ReactNode;
  forceState?: ForcedState;
};

export function Button({ variant = "plain", icon, forceState, children, ...props }: ButtonProps) {
  return (
    <RACButton
      {...props}
      onPressStart={(e) => {
        buzz();
        props.onPressStart?.(e);
      }}
      isDisabled={props.isDisabled || forceState === "disabled"}
      className={classes("ds-button", `ds-button--${variant}`, forceStateClass(forceState))}
    >
      {icon}
      <span className="ds-button__label">{children}</span>
    </RACButton>
  );
}
