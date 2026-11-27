// SPDX-License-Identifier: Apache-2.0
// A bar (toolbar or side panel) on layer 1. Arrow keys move between its controls.
import type { ReactNode } from "react";
import { Toolbar } from "react-aria-components";
import "./bar.css";

export type BarProps = { label: string; children: ReactNode };

export function Bar({ label, children }: BarProps) {
  return (
    <Toolbar aria-label={label} className="ds-bar">
      {children}
    </Toolbar>
  );
}
