// SPDX-License-Identifier: AGPL-3.0-or-later
// Settings, laid out as HomePix's: one card, a group per folder (its left-out folders under it), then Add folder, which
// opens the computer's own folder window. Adding, leaving out and Auto start are the computer's
// own (a phone sees the folders; the server refuses changes from it), as is the version and its update.
import { AppUpdateOffer, AutoStart, Button, Dialog, ThemeSetting, UpdateOffer } from "@home/design";
import { useEffect, useState } from "react";
import {
  bringBack,
  getSettings,
  pickFolder,
  pickLeftOut,
  removeFolder,
  type Settings as SettingsState,
  setStartWithComputer,
} from "./api.ts";
import { Library } from "./Library.tsx";

const folderName = (path: string) => path.split(/[\\/]/).filter(Boolean).pop() ?? path;

export function Settings({ owner }: { owner: boolean }) {
  const [settings, setSettings] = useState<SettingsState | null>(null);
  const [said, setSaid] = useState<string | null>(null);
  const [removing, setRemoving] = useState<string | null>(null);

  useEffect(() => {
    getSettings()
      .then(setSettings)
      .catch(() => setSettings(null));
  }, []);

  async function run(action: () => Promise<SettingsState>) {
    try {
      setSettings(await action());
    } catch (e) {
      setSaid(e instanceof Error ? e.message : "Something went wrong.");
    }
  }

  async function addFolder() {
    try {
      const r = await pickFolder();
      setSettings(r);
      if (r.result === "unavailable") setSaid(r.message);
    } catch {
      setSaid("HomeDocs couldn't open the folder window.");
    }
  }

  async function leaveOutIn() {
    try {
      const r = await pickLeftOut();
      setSettings(r);
      if (r.result === "unavailable") setSaid(r.message);
    } catch {
      setSaid("HomeDocs couldn't open the folder window.");
    }
  }

  if (!settings) return <p className="hd-muted">Loading…</p>;
  const leftOutUnder = (folder: string) => settings.left_out.filter((p) => p.startsWith(folder));
  return (
    <section className="ds-card ds-settings">
      <Library />
      <h2>Folders</h2>
      {settings.folders.length === 0 && <p className="hd-muted">No folders yet. Add one to search its documents.</p>}
      {settings.folders.map((f) => (
        <div className="ds-group" key={f}>
          <div className="hd-folder-row">
            <span className="hd-folder-name">
              <strong>{f === settings.added_folder ? "Added documents" : folderName(f)}</strong>
              <span className="hd-muted">{f}</span>
            </span>
            {owner && <Button onPress={leaveOutIn}>Leave out a folder…</Button>}
            {owner && f !== settings.added_folder && <Button onPress={() => setRemoving(f)}>Remove</Button>}
          </div>
          {leftOutUnder(f).map((l) => (
            <div className="hd-folder-row hd-folder-left" key={l}>
              <span className="hd-folder-name">Left out: {l}</span>
              {owner && <Button onPress={() => run(() => bringBack(l))}>Bring back</Button>}
            </div>
          ))}
        </div>
      ))}
      {owner && (
        <Button variant="primary" onPress={addFolder}>
          Add folder
        </Button>
      )}
      <ThemeSetting app="HomeDocs" />
      {owner && (
        <>
          <AutoStart
            app="HomeDocs"
            isOn={settings.start_with_computer}
            onChange={(on) => run(() => setStartWithComputer(on))}
          />
          <UpdateOffer app="HomeDocs" />
        </>
      )}
      <AppUpdateOffer app="HomeDocs" />
      <Dialog
        title="Settings"
        isOpen={said !== null}
        onOpenChange={(open) => !open && setSaid(null)}
        actions={
          <Button variant="primary" onPress={() => setSaid(null)}>
            OK
          </Button>
        }
      >
        {said}
      </Dialog>
      <Dialog
        title={removing ? `Remove “${folderName(removing)}”?` : ""}
        isOpen={removing !== null}
        onOpenChange={(open) => !open && setRemoving(null)}
        actions={
          <>
            <Button onPress={() => setRemoving(null)}>Cancel</Button>
            <Button
              variant="primary"
              onPress={() => {
                const f = removing;
                setRemoving(null);
                if (f) run(() => removeFolder(f));
              }}
            >
              Remove
            </Button>
          </>
        }
      >
        <p>HomeDocs stops searching this folder. The files stay where they are; Add folder brings them back.</p>
      </Dialog>
    </section>
  );
}
