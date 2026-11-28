// SPDX-License-Identifier: AGPL-3.0-or-later
// The ☰ menu: Add folder and Use on your phone (on the computer itself), and what HomePix is doing (indexing,
// unplugged drives, files that couldn't be read, or "Up to date"), as visible text. Nothing of this sits above
// the library (the owner's choice).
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

type Props = { status: IndexStatus; owner: boolean; onAdd: () => void; onPhone: () => void };

export function AppMenu({ status, owner, onAdd, onPhone }: Props) {
  const actions = owner
    ? [
        { id: "add", label: "Add folder" },
        { id: "phone", label: "Use on your phone" },
      ]
    : [];
  const lines = statusLines(status).map((label, i) => ({ id: `status-${i}`, label }));
  return (
    <Menu
      label="HomePix menu"
      trigger={<Pebble label="Menu" icon={<MenuIcon />} />}
      items={[...actions, ...lines]}
      onAction={(id) => {
        if (id === "add") onAdd();
        else if (id === "phone") onPhone();
      }}
    />
  );
}
