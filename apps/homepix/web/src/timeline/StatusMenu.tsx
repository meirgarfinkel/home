// SPDX-License-Identifier: AGPL-3.0-or-later
// What HomePix is doing, in the menu (the owner's choice: nothing above the library): indexing progress,
// unplugged drives, files that couldn't be read, or "Up to date". Each line is visible text.
import { Menu, Pebble } from "@home/design";
import { Menu as MenuIcon } from "lucide-react";
import type { IndexStatus } from "../api.ts";
import { number, photos } from "./format.ts";

export function statusLines(status: IndexStatus): string[] {
  const lines: string[] = [];
  if (status.scanning) lines.push(`Looking through ${status.scanning}…`);
  if (status.state === "indexing" && status.total > 0)
    lines.push(`Indexing ${number(status.done)} of ${number(status.total)}`);
  if (status.state === "error" && status.message) lines.push(status.message);
  for (const o of status.offline) lines.push(`${o.label} is unplugged: ${photos(o.count)} offline`);
  if (status.unreadable > 0)
    lines.push(`${number(status.unreadable)} ${status.unreadable === 1 ? "file couldn't" : "files couldn't"} be read`);
  return lines.length ? lines : ["Up to date"];
}

export function StatusMenu({ status }: { status: IndexStatus }) {
  const items = statusLines(status).map((label, i) => ({ id: `status-${i}`, label }));
  return (
    <Menu label="Status" trigger={<Pebble label="Menu" icon={<MenuIcon />} />} items={items} onAction={() => {}} />
  );
}
