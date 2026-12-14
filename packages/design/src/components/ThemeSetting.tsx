// SPDX-License-Identifier: Apache-2.0
// Theme, on every app's Settings page: System (the device's own setting), Light or Dark, for this device only.
import { useState } from "react";
import { chooseTheme, savedTheme, type ThemeChoice } from "../theme.ts";
import { SegmentedControl } from "./SegmentedControl.tsx";

const CHOICES: { id: ThemeChoice; label: string }[] = [
  { id: "system", label: "System" },
  { id: "day", label: "Light" },
  { id: "night", label: "Dark" },
];

export function ThemeSetting({ app }: { app: string }) {
  const [theme, setTheme] = useState<ThemeChoice>(() => savedTheme(app));
  return (
    <>
      <h2>Theme</h2>
      <div className="ds-group">
        <SegmentedControl
          label="Theme"
          options={CHOICES}
          selected={theme}
          onChange={(t) => {
            setTheme(t);
            chooseTheme(app, t);
          }}
        />
      </div>
    </>
  );
}
