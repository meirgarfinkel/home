// SPDX-License-Identifier: AGPL-3.0-or-later
// Settings (☰ → Settings, on the computer and the phone): the library's folders, then imports, then (where Share
// is) how photos are shared from this phone, then the theme, then (on the computer) Auto start, the version and its update. Add, and Leave out a folder…, need the computer's own folder window, so
// elsewhere they're replaced by words; Remove and Bring back work from anywhere. Nothing here touches a file:
// HomePix only forgets, hides or shows.
import { AppUpdateOffer, AutoStart, Button, Dialog, SegmentedControl, ThemeSetting, UpdateOffer } from "@home/design";
import { useCallback, useEffect, useState } from "react";
import {
  bringBack,
  getAutoStart,
  getLibraries,
  type LeaveOutResult,
  type LibraryFolder,
  leaveOut,
  type Me,
  type PickResult,
  pickFolder,
  removeLibrary,
  setAutoStart,
} from "../api.ts";
import { addFolderMessage } from "../timeline/addFolder.ts";
import { photos } from "../timeline/format.ts";
import { canShare, type ShareSize, setShareSize, shareSize } from "../viewer/share.ts";
import { Imports } from "./Imports.tsx";
import { leaveOutMessage } from "./leaveOut.ts";
import { useTypedFolder } from "./TypedFolder.tsx";
import "./settings.css";

type Props = { me: Me; onChanged: () => void }; // onChanged: the timeline has something new to show

const SIZES: Record<ShareSize, string> = {
  original: "The photo exactly as it is, at full quality. Slower to send.",
  smaller:
    "2,048 pixels on the long side: quicker to send and still sharp on a phone. Its date and place are kept. Videos are always sent as they are.",
};

/** Sharing from this phone: how photos are shared from here (kept on this phone only). */
function SharingHere() {
  const [size, setSize] = useState<ShareSize>(shareSize);
  return (
    <>
      <h2>Sharing from this phone</h2>

      <p>Share photos as</p>
      <SegmentedControl
        label="Share photos as"
        options={[
          { id: "original", label: "Original quality" },
          { id: "smaller", label: "Smaller, quicker to send" },
        ]}
        selected={size}
        onChange={(s) => {
          setShareSize(s);
          setSize(s);
        }}
      />
      <p className="hp-muted">{SIZES[size]}</p>
    </>
  );
}

export function Settings({ me, onChanged }: Props) {
  const onComputer = me.kind === "owner";
  const [folders, setFolders] = useState<LibraryFolder[] | null>(null);
  const reload = useCallback(() => {
    getLibraries()
      .then(setFolders)
      .catch(() => {});
  }, []);
  useEffect(() => reload(), [reload]);
  const changed = () => {
    reload();
    onChanged();
  };

  const [said, setSaid] = useState<{ title: string; text: string } | null>(null);
  const typed = useTypedFolder(); // (no folder window here: the path is typed)
  const added = (r: PickResult) => {
    if (r.result === "added") changed();
    const text = addFolderMessage(r);
    if (text) setSaid({ title: "Add folder", text });
  };
  const addFolder = async () => {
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
      setSaid({ title: "Add folder", text: "HomePix couldn't open the folder window." });
    }
  };
  const leftOut = (r: LeaveOutResult, folder: LibraryFolder) => {
    if (r.result === "left-out") changed();
    const text = leaveOutMessage(r, folder.label);
    if (text) setSaid({ title: "Leave out a folder", text });
  };
  const leaveOutIn = async (folder: LibraryFolder) => {
    try {
      const r = await leaveOut(folder.id);
      if (r.result !== "unavailable") return leftOut(r, folder);
      typed.ask({
        title: "Leave out a folder",
        reason: r.message,
        send: async (path) => {
          const again = await leaveOut(folder.id, path);
          if (again.result === "not-a-folder") return again.message;
          leftOut(again, folder);
          return null;
        },
      });
    } catch {
      setSaid({ title: "Leave out a folder", text: "HomePix couldn't open the folder window." });
    }
  };
  const bringBackIn = (folder: LibraryFolder, path: string) =>
    bringBack(folder.id, path)
      .then(changed)
      .catch(() => setSaid({ title: "Bring back", text: "HomePix couldn't bring that folder back. Try again." }));

  const [autoStart, setAuto] = useState<boolean | null>(null); // (null: not known yet, or not this computer)
  useEffect(() => {
    if (!onComputer) return;
    getAutoStart()
      .then((r) => setAuto(r.on))
      .catch(() => {});
  }, [onComputer]);
  const turnAutoStart = (on: boolean) =>
    setAutoStart(on)
      .then((r) => setAuto(r.on))
      .catch(() => setSaid({ title: "Auto start", text: "HomePix couldn't change Auto start. Try again." }));

  // Remove asks first (adding a big folder again means reading it all again); the files themselves stay
  const [removing, setRemoving] = useState<{ folder: LibraryFolder; failed: boolean } | null>(null);
  const confirmRemove = async () => {
    if (!removing) return;
    try {
      await removeLibrary(removing.folder.id);
      setRemoving(null);
      changed();
    } catch {
      setRemoving({ ...removing, failed: true });
    }
  };

  return (
    <div className="hp-settings ds-column">
      <section className="ds-card ds-settings">
        <h2>Library folders</h2>
        {!onComputer && <p className="hp-muted">Choose folders on the computer</p>}
        {folders?.map((f) => (
          <div className="ds-group" key={f.id}>
            <div className="hp-folder-row">
              <span className="hp-folder-name">
                <strong>{f.label}</strong>
                <span className="hp-muted">
                  {f.path ?? "Not connected"} · {photos(f.count)}
                </span>
              </span>
              {onComputer && <Button onPress={() => leaveOutIn(f)}>Leave out a folder…</Button>}
              <Button onPress={() => setRemoving({ folder: f, failed: false })}>Remove</Button>
            </div>
            {f.leftOut.map((l) => (
              <div className="hp-folder-row hp-folder-left" key={l.path}>
                <span className="hp-folder-name">
                  Left out: {l.path} · {photos(l.count)}
                </span>
                <Button onPress={() => bringBackIn(f, l.path)}>Bring back</Button>
              </div>
            ))}
          </div>
        ))}
        {onComputer && <Button onPress={addFolder}>Add folder</Button>}
        <Imports me={me} onChanged={onChanged} />
        {canShare() && <SharingHere />}
        <ThemeSetting app="HomePix" />
        {onComputer && autoStart !== null && <AutoStart app="HomePix" isOn={autoStart} onChange={turnAutoStart} />}
        {onComputer && <UpdateOffer app="HomePix" />}
        <AppUpdateOffer app="HomePix" />
        <Dialog
          title={said?.title ?? ""}
          isOpen={said !== null}
          onOpenChange={(open) => !open && setSaid(null)}
          actions={
            <Button variant="primary" onPress={() => setSaid(null)}>
              OK
            </Button>
          }
        >
          {said?.text}
        </Dialog>
        <Dialog
          title={removing ? `Remove “${removing.folder.label}”?` : ""}
          isOpen={removing !== null}
          onOpenChange={(open) => !open && setRemoving(null)}
          actions={
            <>
              <Button onPress={() => setRemoving(null)}>Cancel</Button>
              <Button variant="primary" onPress={confirmRemove}>
                Remove
              </Button>
            </>
          }
        >
          {removing && (
            <>
              <p>
                HomePix will forget this folder and its {photos(removing.folder.count)}. The files stay where they are;
                Add folder brings them back.
              </p>
              {removing.failed && <p>HomePix couldn't remove the folder. Try again.</p>}
            </>
          )}
        </Dialog>
      </section>
      {typed.dialog}
    </div>
  );
}
