// SPDX-License-Identifier: AGPL-3.0-or-later
// The ☰ menu: Add folder and Use on your phone (on the computer itself), and what HomePix is doing (indexing,
// unplugged drives, files that couldn't be read, or "Up to date"), as visible text. Nothing of this sits above
// the library (the owner's choice).
import { Menu, Pebble } from "@home/design";
import { Menu as MenuIcon } from "lucide-react";
import type { IndexStatus, LastChange, LibraryFolder } from "../api.ts";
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

type Props = {
  status: IndexStatus;
  owner: boolean;
  change?: LastChange | null; // the last change to files, shown with Undo (or Redo)
  folders?: LibraryFolder[]; // the library's folders, each with Remove (the owner)
  onRemove?: (id: number) => void;
  onAdd: () => void;
  onPhone: () => void;
  onUndo?: () => void;
  onRedo?: () => void;
};

export function AppMenu({ status, owner, change, folders, onAdd, onPhone, onUndo, onRedo, onRemove }: Props) {
  const actions = owner
    ? [
        { id: "add", label: "Add folder" },
        ...(folders ?? []).map((f) => ({ id: `remove-${f.id}`, label: `Remove “${f.label}”` })),
        { id: "phone", label: "Use on your phone" },
      ]
    : [];
  const lines = statusLines(status).map((label, i) => ({ id: `status-${i}`, label }));
  const changed = change
    ? [
        {
          id: "change",
          label: change.state === "waiting" || change.state === "running" ? `${change.summary}…` : change.summary,
        },
        ...(change.canUndo ? [{ id: "undo", label: "Undo" }] : []),
        ...(change.canRedo ? [{ id: "redo", label: "Redo" }] : []),
      ]
    : [];
  return (
    <Menu
      label="HomePix menu"
      trigger={<Pebble label="Menu" icon={<MenuIcon />} />}
      items={[...actions, ...changed, ...lines]}
      onAction={(id) => {
        if (id === "add") onAdd();
        else if (id === "phone") onPhone();
        else if (id.startsWith("remove-")) onRemove?.(Number(id.slice(7)));
        else if (id === "undo") onUndo?.();
        else if (id === "redo") onRedo?.();
      }}
    />
  );
}
