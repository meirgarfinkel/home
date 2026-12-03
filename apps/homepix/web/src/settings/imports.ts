// SPDX-License-Identifier: AGPL-3.0-or-later
// An import's line in Settings (PIX-9.10, 9.12): paused, why it waits, what's waiting for Review, or when it
// last checked and imported. Times are the computer's local time, as the server writes them.
import type { ImportInfo } from "../api.ts";
import { number } from "../timeline/format.ts";

function parse(when: string): Date {
  const [d, t] = when.split(" ");
  const [y, m, day] = (d ?? "").split("-").map(Number);
  const [h, min, s] = (t ?? "0:0:0").split(":").map(Number);
  return new Date(y ?? 0, (m ?? 1) - 1, day ?? 1, h ?? 0, min ?? 0, s ?? 0);
}

const sameDay = (a: Date, b: Date) =>
  a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();

/** "10:42" today, "1 Dec" this year, "1 Dec 2025" before. */
export function when(at: string, now: Date): string {
  const d = parse(at);
  if (sameDay(d, now)) return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
  const day = d.toLocaleString("en-GB", { day: "numeric", month: "short" });
  return d.getFullYear() === now.getFullYear() ? day : `${day} ${d.getFullYear()}`;
}

export function importLine(imp: ImportInfo, now: Date): string {
  if (imp.paused) return "Paused";
  if (imp.waiting) return `Waiting: ${imp.waiting}`;
  if (imp.pending > 0) return `${number(imp.pending)} new, waiting for you to review`;
  if (!imp.checked) return "Not checked yet";
  const checked = `Checked ${when(imp.checked, now)}`;
  if (!imp.imported || !imp.importedCount) return checked;
  return `${checked} · last imported ${number(imp.importedCount)} on ${parse(imp.imported).toLocaleString("en-GB", { day: "numeric", month: "short" })}`;
}
