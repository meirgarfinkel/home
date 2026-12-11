// SPDX-License-Identifier: AGPL-3.0-or-later
// The ☰ menu, in sections set apart by a line: where to go (People, Duplicates, Declutter, Organize library (its preview), Settings, Use on your phone on
// the computer itself, and in the HomePix app its own settings, which the app shows itself); then Undo or Redo,
// each saying what it takes back or brings back; then what HomePix is doing (adding photos, unplugged drives, or
// "Up to date"; not files that couldn't be read, the owner's choice) as plain text, not rows to press. Nothing of
// this sits above the library (the owner's choice); the owner asked for it roomier, plainer, without rows that
// do nothing.
import { Menu, Pebble } from "@home/design";
import { Menu as MenuIcon } from "lucide-react";
import type { IndexStatus, LastChange } from "../api.ts";
import { number, photos } from "./format.ts";

export function statusLines(status: IndexStatus): string[] {
  const lines: string[] = [];
  if (status.scanning) lines.push(`Looking through ${status.scanning}…`);
  if (status.state === "indexing" && status.total > 0)
    lines.push(`Adding photos: ${number(status.done)} of ${number(status.total)}`);
  if (status.state === "error" && status.message) lines.push(status.message);
  for (const o of status.offline) lines.push(`${o.label} is unplugged (${photos(o.count)})`);
  return lines.length ? lines : ["Up to date"];
}

type Props = {
  status: IndexStatus;
  owner: boolean;
  change?: LastChange | null; // the last change to files, shown with Undo (or Redo)
  onSettings: () => void;
  onPhone: () => void;
  onPeople?: () => void;
  onDuplicates?: () => void;
  onDeclutter?: () => void;
  onOrganize?: () => void;
  onUndo?: () => void;
  onRedo?: () => void;
};

type AppBridge = { settings?: () => void };
const app = () => (window as unknown as { HomePixApp?: AppBridge }).HomePixApp;

export function AppMenu({
  status,
  owner,
  change,
  onSettings,
  onPhone,
  onPeople,
  onDuplicates,
  onDeclutter,
  onOrganize,
  onUndo,
  onRedo,
}: Props) {
  const places = [
    ...(onPeople ? [{ id: "people", label: "People" }] : []),
    ...(onDuplicates ? [{ id: "duplicates", label: "Duplicates" }] : []),
    ...(onDeclutter ? [{ id: "declutter", label: "Declutter" }] : []),
    ...(onOrganize ? [{ id: "organize", label: "Organize library" }] : []),
    { id: "settings", label: "Settings" },
    ...(owner ? [{ id: "phone", label: "Use on your phone" }] : []),
    ...(typeof app()?.settings === "function" ? [{ id: "app", label: "Sending from this phone" }] : []),
  ];
  const under = change && (change.state === "waiting" || change.state === "running");
  const history =
    change && !under
      ? [
          ...(change.canUndo ? [{ id: "undo", label: "Undo", description: change.undo ?? change.summary }] : []),
          ...(change.canRedo ? [{ id: "redo", label: "Redo", description: change.redo ?? "" }] : []),
        ]
      : [];
  // a change under way, or one with nothing to take back (it couldn't be done), is said, not offered
  const said = change && history.length === 0 ? [under ? `${change.summary}…` : change.summary] : [];
  // what went wrong in the last change, even when an earlier one can be undone
  if (change?.problem && !said.includes(change.problem)) said.push(change.problem);
  return (
    <Menu
      label="HomePix menu"
      trigger={<Pebble label="Menu" icon={<MenuIcon />} />}
      sections={[
        { id: "places", items: places },
        { id: "history", items: history },
      ]}
      note={[...said, ...statusLines(status)]}
      onAction={(id) => {
        if (id === "people") onPeople?.();
        else if (id === "duplicates") onDuplicates?.();
        else if (id === "declutter") onDeclutter?.();
        else if (id === "organize") onOrganize?.();
        else if (id === "settings") onSettings();
        else if (id === "phone") onPhone();
        else if (id === "app") app()?.settings?.();
        else if (id === "undo") onUndo?.();
        else if (id === "redo") onRedo?.();
      }}
    />
  );
}
