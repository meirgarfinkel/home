// SPDX-License-Identifier: AGPL-3.0-or-later
// Import from a folder / Change import: numbered steps saying what to do (the owner: instructive, no labels to
// decode): the folder new photos arrive in (Comes from), where in the library they go (Goes into), a name (the
// folder's, until one is typed); then three switches in plain words. Folders are chosen with the computer's
// folder window, so this is the computer's only. A problem is said in the form; a folder inside the library asks
// before it's hidden from it.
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

  const phone = editing?.phone ? editing : null; // a phone's import: its photos are sent, and always moved
  const fromShown = comesFrom ?? (editing ? (editing.comesFrom ?? `${editing.comesFromLabel} (not connected)`) : "");
  const intoShown = goesInto ?? (editing ? (editing.goesIntoPath ?? `${editing.goesInto} (not connected)`) : "");
  const year = new Date().getFullYear();
  // the folder's name, until one is typed: one step less
  const chosenFrom = (path: string) => {
    setComesFrom(path);
    if (!name.trim()) setName(path.split(/[\\/]/).filter(Boolean).pop() ?? "");
  };
  const n = phone ? 0 : 1; // (a phone's import has no folder to choose for it)
  const intoStep = `${n + 1}. Where in your library should they go?`;
  const nameStep = `${n + 2}. Name`;

  return (
    <Dialog
      title={editing ? "Change import" : "Import from a folder"}
      isOpen
      onOpenChange={(open) => !open && onClose()}
      actions={
        confirm ? (
          <>
            <Button onPress={() => setConfirm(null)}>Cancel</Button>
            <Button variant="primary" onPress={() => save(true)}>
              Continue
            </Button>
          </>
        ) : (
          <>
            {editing && <Button onPress={remove}>Remove import</Button>}
            <Button onPress={onClose}>Cancel</Button>
            <Button variant="primary" onPress={() => save(false)}>
              {editing ? "Save changes" : "Start importing"}
            </Button>
          </>
        )
      }
    >
      <div className="hp-form">
        {phone && <p className="hp-muted">Photos sent from {phone.name}</p>}
        {!phone && (
          <div className="hp-form-folder">
            <span className="hp-form-label">1. Which folder do new photos arrive in?</span>
            <span className="hp-form-path">{fromShown || "No folder chosen"}</span>
            <Button onPress={() => choose(chooseFrom, chosenFrom)}>Choose folder…</Button>
          </div>
        )}
        <div className="hp-form-folder">
          <span className="hp-form-label">{intoStep}</span>
          <span className="hp-form-path">{intoShown || "No folder chosen"}</span>
          <Button onPress={() => choose(chooseInto, setGoesInto)}>Choose folder…</Button>
        </div>
        <TextField label={nameStep} value={name} onChange={setName} />
        <Switch isSelected={tidy} onChange={setTidy}>
          <span className="hp-form-switch">
            Rename by date and sort into year folders
            <span className="hp-muted">
              Like {year}/{year}_05_01_10_42_00.jpg
            </span>
          </span>
        </Switch>
        {!phone && (
          <Switch isSelected={emptyAfter} onChange={setEmptyAfter}>
            <span className="hp-form-switch">
              Move photos instead of copying them
              <span className="hp-muted">
                Turn off for iCloud or other syncing folders, or they'll be deleted there too.
              </span>
            </span>
          </Switch>
        )}
        <Switch isSelected={askFirst} onChange={setAskFirst}>
          <span className="hp-form-switch">Let me choose which photos to import each time</span>
        </Switch>
        {said && <p className="hp-form-said">{said}</p>}
        {confirm && <p className="hp-form-said">{confirm}</p>}
      </div>
    </Dialog>
  );
}
