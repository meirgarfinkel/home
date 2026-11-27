// SPDX-License-Identifier: Apache-2.0
// Day, night, or follow the system: night and day set data-theme on <html>; system removes it.
export type ThemeChoice = "day" | "night" | "system";

export function applyTheme(choice: ThemeChoice): void {
  const root = document.documentElement;
  if (choice === "system") root.removeAttribute("data-theme");
  else root.setAttribute("data-theme", choice);
}
