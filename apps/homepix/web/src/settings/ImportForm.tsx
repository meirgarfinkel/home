// SPDX-License-Identifier: AGPL-3.0-or-later
// New import / Edit import (the mockup import-form-v2, a folder's import): Name, Comes from and Goes into as paths
// with Choose… (the computer's folder window; no dropdowns), and three switches with their lines. A problem is
// said in the form; a Comes from inside the library asks before it's left out. Only on the computer.
import { Button, Dialog, Switch, TextField } from "@home/design";
import { useState } from "react";
import {
  type ChooseResult,
  chooseFrom,
  chooseInto,
  type ImportInfo,
  type ImportSettings,
  removeImport,
  saveImport,
} from "../api.ts";

type Props = { editing: ImportInfo | null; onClose: () => void; onSaved: () => void };

export function ImportForm({ editing, onClose, onSaved }: Props) {
  const [name, setName] = useState(editing?.name ?? "");
  const [comesFrom, setComesFrom] = useState<string | null>(null); // chosen now (null: as it was)
  const [goesInto, setGoesInto] = useState<string | null>(null);
  const [tidy, setTidy] = useState(editing?.tidy ?? false);
  const [emptyAfter, setEmptyAfter] = useState(editing?.emptyAfter ?? true);
  const [askFirst, setAskFirst] = useState(editing?.askFirst ?? false);
  const [said, setSaid] = useState<string | null>(null);
  const [confirm, setConfirm] = useState<string | null>(null);

  const choose = async (pick: () => Promise<ChooseResult>, set: (p: string) => void) => {
    try {
      const r = await pick();
      if (r.result === "chosen") set(r.path);
      else if (r.result === "unavailable") setSaid(r.message);
    } catch {
      setSaid("HomePix couldn't open the folder window.");
    }
  };

  const save = async (confirmLeaveOut: boolean) => {
    const settings: ImportSettings = { name, comesFrom, goesInto, tidy, emptyAfter, askFirst, confirmLeaveOut };
    try {
      const r = await saveImport(editing?.id ?? null, settings);
      if ("ok" in r) {
        onSaved();
        onClose();
      } else if ("confirm" in r) {
        setSaid(null);
        setConfirm(r.confirm);
      } else {
        setConfirm(null);
        setSaid(r.problem);
      }
    } catch {
      setSaid("HomePix couldn't save the import. Try again.");
    }
  };

  const remove = async () => {
    if (!editing) return;
    try {
      await removeImport(editing.id);
      onSaved();
      onClose();
    } catch {
      setSaid("HomePix couldn't remove the import. Try again.");
    }
  };

  const phone = editing?.phone ? editing : null; // a phone's import: no Comes from, always emptied
  const fromShown = comesFrom ?? (editing ? (editing.comesFrom ?? `${editing.comesFromLabel} (not connected)`) : "");
  const intoShown = goesInto ?? (editing ? (editing.goesIntoPath ?? `${editing.goesInto} (not connected)`) : "");
  const library = (goesInto ?? editing?.goesIntoPath ?? editing?.goesInto ?? "").split("/").filter(Boolean);
  const year = new Date().getFullYear();

  return (
    <Dialog
      title={editing ? "Edit import" : "New import"}
      isOpen
      onOpenChange={(open) => !open && onClose()}
      actions={
        confirm ? (
          <>
            <Button onPress={() => setConfirm(null)}>Cancel</Button>
            <Button variant="primary" onPress={() => save(true)}>
              Leave out and save
            </Button>
          </>
        ) : (
          <>
            {editing && <Button onPress={remove}>Remove</Button>}
            <Button onPress={onClose}>Cancel</Button>
            <Button variant="primary" onPress={() => save(false)}>
              Save
            </Button>
          </>
        )
      }
    >
      <div className="hp-form">
        <p className="hp-muted">
          {phone ? `Photos sent from ${phone.name}` : "Photos another app puts in a folder on this computer"}
        </p>
        <TextField label="Name" value={name} onChange={setName} />
        {!phone && (
          <div className="hp-form-folder">
            <span className="hp-form-label">Comes from · the folder the other app fills</span>
            <span className="hp-form-path">{fromShown || "Not chosen yet"}</span>
            <Button onPress={() => choose(chooseFrom, setComesFrom)}>Choose…</Button>
          </div>
        )}
        <div className="hp-form-folder">
          <span className="hp-form-label">Goes into · a folder in your library</span>
          <span className="hp-form-path">{intoShown || "Not chosen yet"}</span>
          <Button onPress={() => choose(chooseInto, setGoesInto)}>Choose…</Button>
        </div>
        <Switch isSelected={tidy} onChange={setTidy}>
          <span className="hp-form-switch">
            Rename and organize into year folders
            <span className="hp-muted">
              Named by the date taken, in {library.length ? `${library[library.length - 1]}/` : ""}
              {year}/…
            </span>
          </span>
        </Switch>
        {!phone && (
          <Switch isSelected={emptyAfter} onChange={setEmptyAfter}>
            <span className="hp-form-switch">
              Empty that folder after importing
              <span className="hp-muted">
                If the other app copies deletions back (iCloud for Windows does), emptying the folder also deletes them
                there.
              </span>
            </span>
          </Switch>
        )}
        <Switch isSelected={askFirst} onChange={setAskFirst}>
          <span className="hp-form-switch">
            Ask me before importing
            <span className="hp-muted">Shows what's new to tick or untick before anything moves</span>
          </span>
        </Switch>
        {said && <p className="hp-form-said">{said}</p>}
        {confirm && <p className="hp-form-said">{confirm}</p>}
      </div>
    </Dialog>
  );
}
