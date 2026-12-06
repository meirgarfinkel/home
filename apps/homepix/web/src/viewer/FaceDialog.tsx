// SPDX-License-Identifier: AGPL-3.0-or-later
// A tap on a face in the viewer (the old homepix's face menu): a face not named yet asks who it is; a named one
// offers their photos, "Not Ann", "Someone else…" and "No one I know". Each change is one in the journal (Undo).
import { Button, Dialog } from "@home/design";
import { useState } from "react";
import { type Face, hideFaces, nameFaces, notThem } from "../api.ts";
import { NameField } from "../people/NameField.tsx";
import { usePeople } from "../people/PeoplePage.tsx";

type Props = {
  face: Face;
  version: number;
  onClose: () => void;
  onChange: (done: Promise<unknown>) => void;
  onPerson: (id: number) => void;
};

export function FaceDialog({ face, version, onClose, onChange, onPerson }: Props) {
  const [asking, setAsking] = useState(face.name === null); // the name field (else what can be done)
  const [typed, setTyped] = useState("");
  const { list } = usePeople(version);
  const names = (list?.people ?? []).map((p) => p.name).filter((n) => n !== face.name);
  const done = (change: Promise<unknown>) => {
    onClose();
    onChange(change);
  };
  const name = (given = typed) => {
    const who = given.trim();
    if (!who || who === face.name) onClose();
    else done(nameFaces([face.id], who));
  };
  const open = (o: boolean) => !o && onClose();
  if (asking || face.name === null || face.person === null) {
    return (
      <Dialog
        title="Who is this?"
        isOpen
        onOpenChange={open}
        actions={
          <>
            <Button onPress={onClose}>Cancel</Button>
            <Button variant="primary" onPress={() => name()}>
              Name
            </Button>
          </>
        }
      >
        <NameField names={names} value={typed} onChange={setTyped} onEnter={() => name()} onPick={name} autoFocus />
      </Dialog>
    );
  }
  const { name: who, person } = face;
  return (
    <Dialog title={who} isOpen onOpenChange={open} actions={<Button onPress={onClose}>Cancel</Button>}>
      <div className="hp-facebox-actions">
        <Button
          onPress={() => {
            onClose();
            onPerson(person);
          }}
        >{`${who}'s photos`}</Button>
        <Button onPress={() => done(notThem([face.id], person))}>{`Not ${who}`}</Button>
        <Button onPress={() => setAsking(true)}>Someone else…</Button>
        <Button onPress={() => done(hideFaces([face.id]))}>No one I know</Button>
      </div>
    </Dialog>
  );
}
