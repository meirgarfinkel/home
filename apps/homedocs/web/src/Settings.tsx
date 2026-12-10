// SPDX-License-Identifier: AGPL-3.0-or-later
// Settings: the folders searched and what's left out. Changing them is the computer's owner only; a phone sees.
import { Button, Switch, TextField } from "@home/design";
import { useEffect, useState } from "react";
import {
  addFolder,
  bringBack,
  getSettings,
  leaveOut,
  removeFolder,
  type Settings as SettingsState,
  setStartWithComputer,
  TAILNET_QR,
} from "./api.ts";

export function Settings() {
  const [settings, setSettings] = useState<SettingsState | null>(null);
  const [path, setPath] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [qrReady, setQrReady] = useState(true);

  useEffect(() => {
    getSettings()
      .then(setSettings)
      .catch(() => setSettings(null));
  }, []);

  async function run(action: () => Promise<SettingsState>) {
    setError(null);
    try {
      setSettings(await action());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong.");
    }
  }

  if (!settings) return <p>Loading…</p>;
  return (
    <section className="page">
      <h2>On your phone</h2>
      <p>Point your phone's camera at this code, while it's on Tailscale.</p>
      {qrReady ? (
        <img src={TAILNET_QR} alt="QR code for the address on your phone" width={200} height={200} />
      ) : (
        <p>Tailscale isn't ready on this computer yet, so there's no address to show.</p>
      )}
      <Switch isSelected={settings.start_with_computer} onChange={(on) => run(() => setStartWithComputer(on))}>
        Start with this computer
      </Switch>
      <h2>Folders</h2>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          run(() => addFolder(path)).then(() => setPath(""));
        }}
      >
        <TextField label="Folder to search" value={path} onChange={setPath} />
        <Button type="submit">Add folder</Button>
      </form>
      {error && <p role="alert">{error}</p>}
      <ul>
        {settings.folders.map((f) => (
          <li key={f}>
            <p>{f}</p>
            <Button onPress={() => run(() => leaveOut(f))}>Leave out</Button>
            <Button onPress={() => run(() => removeFolder(f))}>Remove</Button>
          </li>
        ))}
      </ul>
      {settings.left_out.length > 0 && (
        <>
          <h2>Left out</h2>
          <ul>
            {settings.left_out.map((f) => (
              <li key={f}>
                <p>{f}</p>
                <Button onPress={() => run(() => bringBack(f))}>Bring back</Button>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
