// SPDX-License-Identifier: AGPL-3.0-or-later
// Day and night, chosen on each device (the computer and a phone may differ): kept in this browser, the system's
// setting until a choice is made.
import { applyTheme, type ThemeChoice } from "@home/design";

const KEY = "homeview-theme";

export function savedTheme(): ThemeChoice {
  const v = localStorage.getItem(KEY);
  return v === "day" || v === "night" ? v : "system";
}

export function chooseTheme(choice: ThemeChoice): void {
  if (choice === "system") localStorage.removeItem(KEY);
  else localStorage.setItem(KEY, choice);
  applyTheme(choice);
}
