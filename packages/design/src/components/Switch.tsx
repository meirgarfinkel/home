// SPDX-License-Identifier: Apache-2.0
// An on/off switch: a track cut into the paper, a raised round thumb; on fills the track with the accent.
import type { ReactNode } from "react";
import { Switch as RACSwitch, type SwitchProps as RACSwitchProps } from "react-aria-components";
import { classes, type ForcedState, forceStateClass } from "./forceState.ts";
import "./switch.css";

export type SwitchProps = Omit<RACSwitchProps, "className" | "children"> & {
  children?: ReactNode;
  forceState?: ForcedState;
};

export function Switch({ children, forceState, ...props }: SwitchProps) {
  return (
    <RACSwitch
      {...props}
      isDisabled={props.isDisabled || forceState === "disabled"}
      className={classes("ds-switch", forceStateClass(forceState))}
    >
      <span className="ds-switch__track" aria-hidden="true">
        <span className="ds-switch__thumb" />
      </span>
      {children}
    </RACSwitch>
  );
}
