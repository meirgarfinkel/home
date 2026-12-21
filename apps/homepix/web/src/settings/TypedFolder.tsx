// SPDX-License-Identifier: AGPL-3.0-or-later
// Where the computer can't show its folder window (a computer with no screen, reached over SSH; ADR 0040), the
// folder's path is typed instead, in a small dialog; the server checks it's a folder there and says why if not.
import { Button, Dialog, TextField } from "@home/design";
import { useState } from "react";

export type TypedAsk = {
  title: string;
  reason: string; // why no window could be shown, from the server
  send: (path: string) => Promise<string | null>; // the typed path; a problem to show, or null when it's done
};

export function useTypedFolder() {
  const [ask, setAsk] = useState<TypedAsk | null>(null);
  const [path, setPath] = useState("");
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const open = (next: TypedAsk) => {
    setPath("");
    setProblem(null);
    setAsk(next);
  };
  const close = () => setAsk(null);
  const submit = async () => {
    if (!ask || !path.trim() || busy) return;
    setBusy(true);
    try {
      const said = await ask.send(path.trim());
      if (said) setProblem(said);
      else close();
    } catch {
      setProblem("HomePix isn't answering. Try again in a moment.");
    } finally {
      setBusy(false);
    }
  };

  const dialog = (
    <Dialog
      title={ask?.title ?? ""}
      isOpen={ask !== null}
      onOpenChange={(isOpen) => !isOpen && close()}
      actions={
        <>
          <Button onPress={close}>Cancel</Button>
          <Button variant="primary" isDisabled={!path.trim() || busy} onPress={submit}>
            Choose
          </Button>
        </>
      }
    >
      <p>{`${ask?.reason ?? ""} Type the folder's path on it instead.`}</p>
      <TextField
        label="Folder"
        value={path}
        onChange={setPath}
        placeholder="/mnt/ssd/Photos"
        autoFocus
        onKeyDown={(e) => {
          if (e.key === "Enter") submit();
        }}
      />
      {problem && <p>{problem}</p>}
    </Dialog>
  );
  return { ask: open, dialog };
}
