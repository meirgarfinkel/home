// SPDX-License-Identifier: AGPL-3.0-or-later
// Settings: the camera in use (Change camera, on the computer), the theme (this device's own), and, on the
// computer, Auto start and updates.
import { AppUpdateOffer, AutoStart, Button, ThemeSetting, UpdateOffer } from "@home/design";
import { useEffect, useState } from "react";
import { getSettings, type Settings as SettingsState, setStartWithComputer } from "./api.ts";

const KIND: Record<string, string> = { kasa: "Kasa", onvif: "ONVIF", rtsp: "Stream address" };

export function Settings({ owner, onChangeCamera }: { owner: boolean; onChangeCamera: () => void }) {
  const [settings, setSettings] = useState<SettingsState | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getSettings()
      .then(setSettings)
      .catch(() => setSettings(null));
  }, []);

  if (!settings) return <p className="hv-muted">Loading…</p>;
  const camera = settings.cameras[0];
  return (
    <section className="ds-card ds-settings">
      <h2>Camera</h2>
      <div className="ds-group">
        {camera ? (
          <>
            <strong>{camera.name}</strong>
            <span className="hv-muted">
              {KIND[camera.kind]} · {camera.host}
              {camera.ptz ? " · moves" : ""}
              {camera.local_only ? " · not linked to an account" : ""}
            </span>
          </>
        ) : (
          <span className="hv-muted">No camera yet.</span>
        )}
        {settings.reader_problem && (
          <p className="hv-error" role="alert">
            {settings.reader_problem}
          </p>
        )}
        {owner && <Button onPress={onChangeCamera}>{camera ? "Change camera" : "Set up a camera"}</Button>}
      </div>
      <ThemeSetting app="HomeView" />
      {owner && (
        <>
          <AutoStart
            app="HomeView"
            isOn={settings.start_with_computer}
            problem={error}
            onChange={(on) =>
              setStartWithComputer(on)
                .then((s) => {
                  setSettings(s);
                  setError(null);
                })
                .catch((e: unknown) => setError(e instanceof Error ? e.message : "That didn't work."))
            }
          />
          <UpdateOffer app="HomeView" />
        </>
      )}
      <AppUpdateOffer app="HomeView" />
    </section>
  );
}
