// SPDX-License-Identifier: Apache-2.0
// Day, night, or follow the system: night and day set data-theme on <html>; system removes it. The choice is each
// device's own (the computer and a phone may differ): kept in its browser, the system's until one is made.
export type ThemeChoice = "day" | "night" | "system";

export function applyTheme(choice: ThemeChoice): void {
  const root = document.documentElement;
  if (choice === "system") root.removeAttribute("data-theme");
  else root.setAttribute("data-theme", choice);
}

const key = (app: string) => `${app.toLowerCase()}-theme`;

export function savedTheme(app: string): ThemeChoice {
  try {
    const v = localStorage.getItem(key(app));
    return v === "day" || v === "night" ? v : "system";
  } catch {
    return "system"; // (a browser that keeps nothing)
  }
}

export function chooseTheme(app: string, choice: ThemeChoice): void {
  applyTheme(choice);
  try {
    if (choice === "system") localStorage.removeItem(key(app));
    else localStorage.setItem(key(app), choice);
  } catch {
    // (a browser that keeps nothing: the choice lasts until the page is reloaded)
  }
}
