// SPDX-License-Identifier: AGPL-3.0-or-later
// How numbers, months and lengths are written on screen.

export const number = (n: number) => n.toLocaleString("en-US");

/** Whether a group's key is a month ("2026-05"), not a search's own group ("matches", "undated"). */
export const isMonth = (key: string) => /^\d{4}-\d\d$/.test(key);

export function monthName(month: string): string {
  const [y, m] = month.split("-").map(Number);
  return `${new Date(y!, m! - 1, 1).toLocaleString("en-US", { month: "long" })} ${y}`;
}

export function photos(n: number): string {
  return `${number(n)} ${n === 1 ? "photo" : "photos"}`;
}

export function length(seconds: number): string {
  const s = Math.round(seconds);
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const ss = String(s % 60).padStart(2, "0");
  return h ? `${h}:${String(m).padStart(2, "0")}:${ss}` : `${m}:${ss}`;
}
