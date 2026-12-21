// SPDX-License-Identifier: AGPL-3.0-or-later
// The setup's last step in HomePix: the folders that hold your photos (Add folder, as on Settings: the computer's
// folder window, or the path typed where none can show). At least one before Finish; reading starts as each is added.
import { Button } from "@home/design";
import { useCallback, useEffect, useState } from "react";
import { getLibraries, type LibraryFolder, type PickResult, pickFolder } from "../api.ts";
import { useTypedFolder } from "../settings/TypedFolder.tsx";
import { addFolderMessage } from "../timeline/addFolder.ts";

export function YourPhotos({ finish }: { finish: () => Promise<void> }) {
  const [folders, setFolders] = useState<LibraryFolder[]>([]);
  const [said, setSaid] = useState<string | null>(null);
  const typed = useTypedFolder();
  const reload = useCallback(() => {
    getLibraries()
      .then(setFolders)
      .catch(() => {});
  }, []);
  useEffect(() => reload(), [reload]);

  const added = (r: PickResult) => {
    if (r.result === "added") reload();
    setSaid(addFolderMessage(r));
  };
  const addFolder = async () => {
    setSaid(null);
    try {
      const r = await pickFolder();
      if (r.result !== "unavailable") return added(r);
      typed.ask({
        title: "Add folder",
        reason: r.message,
        send: async (path) => {
          const again = await pickFolder(path);
          if (again.result === "not-a-folder") return again.message;
          added(again);
          return null;
        },
      });
    } catch {
      setSaid("HomePix couldn't open the folder window.");
    }
  };
  const done = () => finish().catch(() => setSaid("HomePix isn't answering. Try again in a moment."));

  return (
    <>
      <p>
        Choose the folders that hold your photos and videos. HomePix reads them; it never moves or changes a file unless
        you ask it to.
      </p>
      {folders.length > 0 && (
        <ul className="hp-setup-folders">
          {folders.map((f) => (
            <li key={f.id}>{f.path ?? f.label}</li>
          ))}
        </ul>
      )}
      <Button onPress={addFolder}>{folders.length ? "Add another folder" : "Add folder"}</Button>
      {said && <p role="alert">{said}</p>}
      <Button variant="primary" isDisabled={folders.length === 0} onPress={done}>
        Finish
      </Button>
      {folders.length === 0 && <p className="ds-muted">Add a folder to finish.</p>}
      {typed.dialog}
    </>
  );
}
