// SPDX-License-Identifier: AGPL-3.0-or-later
// New import automation first asks where new photos come from: a phone goes to Use on your phone (pairing),
// a folder on this computer to the steps. Change import automation goes straight to the steps.
// New import automation / Change import automation, in numbered steps that say what to do (the owner: no labels
// to decode, nothing to work out). 1. Name. 2. Which folder new photos arrive in: the photo-sync folders found on
// this computer (iCloud, Dropbox, OneDrive), else a new folder named after it, chosen already. 3. Where they go:
// a new folder named after it in the library, or renamed by date into the library's year folders (no folder to
// choose then); the library is asked only when there's more than one. Another folder can always be chosen with
// the computer's folder window, so this is the computer's only. Then two switches; the move warning looks like
// one. A problem is said in the form; a folder inside the library asks before it's hidden from it.
import { Button, Dialog, Switch, TextField } from "@home/design";
import { useEffect, useState } from "react";
import {
  type ChooseResult,
  chooseFrom,
  chooseInto,
  getSuggestions,
  type ImportInfo,
  type ImportSettings,
  removeImport,
  type Suggestions,
  saveImport,
} from "../api.ts";
import { useTypedFolder } from "./TypedFolder.tsx";

type Props = { editing: ImportInfo | null; onClose: () => void; onSaved: () => void };
type From = { kind: "current" } | { kind: "new" } | { kind: "path"; path: string };
type Into = { kind: "current" } | { kind: "named" } | { kind: "years" } | { kind: "path"; path: string };

const lastPart = (path: string) => path.split(/[\\/]/).filter(Boolean).pop() ?? "";

export function ImportForm({ editing, onClose, onSaved }: Props) {
  const phone = editing?.phone ? editing : null; // a phone's import: its photos are sent, and always moved
  const [name, setName] = useState(editing?.name ?? "");
  const [ideas, setIdeas] = useState<Suggestions | null>(null);
  const [from, setFrom] = useState<From | null>(editing ? { kind: "current" } : null);
  const [chosenFrom, setChosenFrom] = useState<string | null>(null); // another folder chosen in the window
  const [into, setInto] = useState<Into>(editing ? { kind: "current" } : { kind: "named" });
  const [chosenInto, setChosenInto] = useState<string | null>(null);
  const [library, setLibrary] = useState<number | null>(null);
  const [emptyAfter, setEmptyAfter] = useState(editing?.emptyAfter ?? true);
  const [askFirst, setAskFirst] = useState(editing?.askFirst ?? false);
  const [said, setSaid] = useState<string | null>(null);
  const [confirm, setConfirm] = useState<string | null>(null);
  const [asking, setAsking] = useState(!editing); // (Where do new photos come from?)

  // what's on this computer: the first found folder (or a new one) and the first library are chosen already
  useEffect(() => {
    getSuggestions()
      .then((s) => {
        setIdeas(s);
        setLibrary(s.libraries[0]?.id ?? null);
        if (editing) return;
        const first = s.found[0];
        setFrom(first ? { kind: "path", path: first.path } : { kind: "new" });
        setEmptyAfter(!first); // (a sync folder's photos are copied; see pickFrom)
      })
      .catch(() => {});
  }, [editing]);

  /** Choosing where photos come from also sets Move: a sync folder's photos are copied (moving them would
   * delete them in the other app too); a folder of HomePix's own, or one chosen, is emptied. */
  const pickFrom = (next: From) => {
    setFrom(next);
    if (next.kind === "new") setEmptyAfter(true);
    if (next.kind === "path") setEmptyAfter(!ideas?.found.some((f) => f.path === next.path));
  };

  const typed = useTypedFolder(); // (no folder window here: the path is typed)
  const choose = async (pick: (path?: string) => Promise<ChooseResult>, done: (p: string) => void) => {
    try {
      const r = await pick();
      if (r.result === "chosen") done(r.path);
      else if (r.result === "unavailable")
        typed.ask({
          title: "Choose a folder",
          reason: r.message,
          send: async (path) => {
            const again = await pick(path);
            if (again.result === "not-a-folder") return again.message;
            if (again.result === "chosen") done(again.path);
            return null;
          },
        });
    } catch {
      setSaid("HomePix couldn't open the folder window.");
    }
  };

  const save = async (confirmLeaveOut: boolean) => {
    const tidy = into.kind === "years" || (into.kind === "current" && !!editing?.tidy);
    const settings: ImportSettings = {
      name,
      comesFrom: from?.kind === "path" ? from.path : null,
      newFolder: from?.kind === "new",
      goesInto: into.kind === "path" ? into.path : null,
      intoLibrary: into.kind === "named" || into.kind === "years" ? library : null,
      tidy,
      emptyAfter,
      askFirst,
      confirmLeaveOut,
    };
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
      setSaid("HomePix couldn't save the import automation. Try again.");
    }
  };

  const remove = async () => {
    if (!editing) return;
    try {
      await removeImport(editing.id);
      onSaved();
      onClose();
    } catch {
      setSaid("HomePix couldn't remove the import automation. Try again.");
    }
  };

  const libs = ideas?.libraries ?? [];
  const lib = libs.find((l) => l.id === library)?.label ?? "your library";
  const shownName = name.trim() || "…";
  const year = new Date().getFullYear();
  const step = (n: number) => `${phone ? n - 1 : n}.`;
  const same = (a: From | Into | null, b: From | Into) => JSON.stringify(a) === JSON.stringify(b);

  const toPhone = () => {
    window.history.pushState(null, "", "/phone");
    window.dispatchEvent(new PopStateEvent("popstate"));
    onClose();
  };

  if (asking)
    return (
      <Dialog
        title="New import automation"
        isOpen
        onOpenChange={(open) => !open && onClose()}
        actions={<Button onPress={onClose}>Cancel</Button>}
      >
        <div className="hp-form">
          <p className="hp-form-label">Where do new photos come from?</p>
          <div className="hp-form-sources">
            <Button onPress={toPhone}>A phone</Button>
            <Button onPress={() => setAsking(false)}>A folder on this computer</Button>
          </div>
        </div>
      </Dialog>
    );

  return (
    <>
      <Dialog
        title={editing ? "Change import automation" : "New import automation"}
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
          <TextField label="1. Name" value={name} onChange={setName} />

          {!phone && (
            <fieldset className="hp-form-step">
              <legend className="hp-form-label">2. Which folder do new photos arrive in?</legend>
              {editing && (
                <Choice
                  group="from"
                  checked={same(from, { kind: "current" })}
                  onChange={() => pickFrom({ kind: "current" })}
                >
                  {editing.comesFrom ?? `${editing.comesFromLabel} (not connected)`}
                </Choice>
              )}
              {ideas?.found.map((f) => (
                <Choice
                  group="from"
                  key={f.path}
                  checked={same(from, { kind: "path", path: f.path })}
                  onChange={() => pickFrom({ kind: "path", path: f.path })}
                >
                  {f.label} <span className="hp-muted">{f.path}</span>
                </Choice>
              ))}
              {ideas && !ideas.found.length && !editing && (
                <Choice group="from" checked={same(from, { kind: "new" })} onChange={() => pickFrom({ kind: "new" })}>
                  A new folder: {ideas.newFolderIn}/{shownName}
                </Choice>
              )}
              {chosenFrom && (
                <Choice
                  group="from"
                  checked={same(from, { kind: "path", path: chosenFrom })}
                  onChange={() => pickFrom({ kind: "path", path: chosenFrom })}
                >
                  {chosenFrom}
                </Choice>
              )}
              <span>
                <Button
                  onPress={() =>
                    choose(chooseFrom, (p) => {
                      setChosenFrom(p);
                      pickFrom({ kind: "path", path: p });
                      if (!name.trim()) setName(lastPart(p));
                    })
                  }
                >
                  Choose another folder…
                </Button>
              </span>
            </fieldset>
          )}

          <fieldset className="hp-form-step">
            <legend className="hp-form-label">{step(3)} Where should they go?</legend>
            {libs.length > 1 && (
              <div className="hp-form-libraries">
                {libs.map((l) => (
                  <Choice group="library" key={l.id} checked={library === l.id} onChange={() => setLibrary(l.id)}>
                    {l.label}
                  </Choice>
                ))}
              </div>
            )}
            {editing && (
              <Choice
                group="into"
                checked={same(into, { kind: "current" })}
                onChange={() => setInto({ kind: "current" })}
              >
                {editing.goesInto}
                {editing.tidy ? ", renamed by date into year folders" : ""}
              </Choice>
            )}
            <Choice group="into" checked={same(into, { kind: "named" })} onChange={() => setInto({ kind: "named" })}>
              Into a new folder: {lib}/{shownName}
            </Choice>
            <Choice group="into" checked={same(into, { kind: "years" })} onChange={() => setInto({ kind: "years" })}>
              Renamed by date, into year folders: {lib}/{year}/…
            </Choice>
            {chosenInto && (
              <Choice
                group="into"
                checked={same(into, { kind: "path", path: chosenInto })}
                onChange={() => setInto({ kind: "path", path: chosenInto })}
              >
                {chosenInto}
              </Choice>
            )}
            <span>
              <Button
                isDisabled={into.kind === "years"} // (renamed by date: the year folders are made for it)
                onPress={() =>
                  choose(chooseInto, (p) => {
                    setChosenInto(p);
                    setInto({ kind: "path", path: p });
                  })
                }
              >
                Choose another folder…
              </Button>
            </span>
          </fieldset>

          {!phone && (
            <div className="hp-form-option">
              <Switch isSelected={emptyAfter} onChange={setEmptyAfter}>
                Move photos instead of copying them
              </Switch>
              <p className="hp-form-warning">
                <span aria-hidden="true">⚠</span>{" "}
                <span>Not for iCloud or other syncing folders: it deletes them there too.</span>
              </p>
            </div>
          )}
          <div className="hp-form-option">
            <Switch isSelected={askFirst} onChange={setAskFirst}>
              Let me choose which photos to import each time
            </Switch>
          </div>
          {said && <p className="hp-form-said">{said}</p>}
          {confirm && <p className="hp-form-said">{confirm}</p>}
        </div>
      </Dialog>
      {typed.dialog}
    </>
  );
}

/** One choice in a step (a radio button; a step's choices share a name, so the arrow keys move between them). */
function Choice({
  group,
  checked,
  onChange,
  children,
}: {
  group: "from" | "into" | "library";
  checked: boolean;
  onChange: () => void;
  children: React.ReactNode;
}) {
  return (
    <label className="hp-choice">
      <input type="radio" name={group} checked={checked} onChange={onChange} />
      <span>{children}</span>
    </label>
  );
}
