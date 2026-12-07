// SPDX-License-Identifier: AGPL-3.0-or-later
// Quit HomePix, from ☰ on this computer: asked first, since phones lose it until it's started again here.
import { Button, Dialog } from "@home/design";
import { useState } from "react";
import { quitApp } from "./api.ts";

type Props = { isOpen: boolean; onClose: () => void; onQuit: () => void };

export function QuitDialog({ isOpen, onClose, onQuit }: Props) {
  const [failed, setFailed] = useState(false);
  const quit = () => {
    setFailed(false);
    quitApp()
      .then(onQuit)
      .catch(() => setFailed(true));
  };
  return (
    <Dialog
      title="Quit HomePix?"
      isOpen={isOpen}
      onOpenChange={(open) => !open && onClose()}
      actions={
        <>
          <Button onPress={onClose}>Cancel</Button>
          <Button variant="primary" onPress={quit}>
            Quit
          </Button>
        </>
      }
    >
      <p>Phones can't reach HomePix until it's started again on this computer.</p>
      {failed && <p>HomePix isn't answering. Try again in a moment.</p>}
    </Dialog>
  );
}

// What the page shows once HomePix has quit (the server is gone: nothing here can start it again).
export function Stopped() {
  return (
    <main className="hp-stopped">
      <p>HomePix has stopped.</p>
      <p>Start it again from the applications menu.</p>
    </main>
  );
}
