// SPDX-License-Identifier: AGPL-3.0-or-later
// Settings: the camera in use (Change camera, on the computer), day and night (this device's own), and, on the
// computer, Start with this computer and updates.
import { Button, SegmentedControl, Switch, type ThemeChoice, UpdateOffer } from "@home/design";
import { useEffect, useState } from "react";
import { getSettings, type Settings as SettingsState, setStartWithComputer } from "./api.ts";
import { chooseTheme, savedTheme } from "./theme.ts";

const KIND: Record<string, string> = { kasa: "Kasa", onvif: "ONVIF", rtsp: "Stream address" };

export function Settings({ owner, onChangeCamera }: { owner: boolean; onChangeCamera: () => void }) {
  const [settings, setSettings] = useState<SettingsState | null>(null);
  const [theme, setTheme] = useState<ThemeChoice>(savedTheme);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getSettings()
      .then(setSettings)
      .catch(() => setSettings(null));
  }, []);

  if (!settings) return <p className="hv-muted">Loading…</p>;
  const camera = settings.cameras[0];
  return (
    <section className="hv-settings">
      <h2>Camera</h2>
      <div className="ds-card">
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
      <h2>Day and night</h2>
      <SegmentedControl
        label="Day and night on this device"
        options={[
          { id: "system", label: "Automatic" },
          { id: "day", label: "Day" },
          { id: "night", label: "Night" },
        ]}
        selected={theme}
        onChange={(t) => {
          setTheme(t);
          chooseTheme(t);
        }}
      />
      {owner && (
        <>
          <h2>This computer</h2>
          <Switch
            isSelected={settings.start_with_computer}
            onChange={(on) =>
              setStartWithComputer(on)
                .then(setSettings)
                .catch((e: unknown) => setError(e instanceof Error ? e.message : "That didn't work."))
            }
          >
            Start with this computer
          </Switch>
          {error && <p className="hv-error">{error}</p>}
          <UpdateOffer app="HomeView" />
        </>
      )}
    </section>
  );
}
