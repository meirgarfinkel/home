// SPDX-License-Identifier: Apache-2.0
// An installed app's version and update, for its Settings page on the computer (the tray offers the same).
// The server checks daily and downloads a newer version before it's offered; Check now looks at once. A copy run
// from source says so, and its Check now tells the newest release. A .deb on a computer with no screen (a Raspberry Pi
// reached over SSH) can't open an installer: the page shows the command to type there instead. After an update that restarts the app, the page reloads once the new version answers.
import { useEffect, useState } from "react";
import { getJson, sendJson } from "../http.ts";
import { Button } from "./Button.tsx";
import "./update.css";

type Status = {
  version: string | null;
  can_update: boolean;
  offer: string | null;
  restarts: boolean;
  latest?: string | null; // (run from source: the newest release, once checked)
  by_hand?: string | null; // (a .deb on a computer with no screen: the command that updates it)
};

const RELOAD_EVERY_MS = 2000;

export function UpdateOffer({ app }: { app: string }) {
  const [status, setStatus] = useState<Status | null>(null);
  const [said, setSaid] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [updatingFrom, setUpdatingFrom] = useState<string | null>(null);

  useEffect(() => {
    getJson<Status>("/api/update")
      .then(setStatus)
      .catch(() => setStatus(null));
  }, []);

  // While the app restarts the server is gone for a moment; once it answers with a new version, show it.
  useEffect(() => {
    if (!updatingFrom) return;
    const timer = setInterval(() => {
      getJson<Status>("/api/update")
        .then((s) => s.version !== updatingFrom && window.location.reload())
        .catch(() => {});
    }, RELOAD_EVERY_MS);
    return () => clearInterval(timer);
  }, [updatingFrom]);

  if (!status) return null;

  async function checkNow() {
    setBusy(true);
    setSaid(null);
    try {
      const s = await sendJson<Status>("POST", "/api/update/check");
      setStatus(s);
      if (!s.can_update) setSaid(s.latest ? `The newest release is ${app} ${s.latest}.` : `${app} has no release yet.`);
      else if (!s.offer) setSaid("This is the newest version.");
    } catch (e) {
      setSaid(e instanceof Error ? e.message : `${app} couldn't check for updates.`);
    } finally {
      setBusy(false);
    }
  }

  async function update() {
    setBusy(true);
    setSaid(null);
    try {
      const s = await sendJson<Status>("POST", "/api/update");
      if (s.restarts) {
        setUpdatingFrom(s.version);
        setSaid(`${app} is updating and will open again in a moment.`);
      } else {
        setSaid(`Your computer's installer opened. Restart ${app} once it's done.`);
        setBusy(false);
      }
    } catch (e) {
      setSaid(e instanceof Error ? e.message : `${app} couldn't update.`);
      setBusy(false);
    }
  }

  if (!status.can_update) {
    return (
      <>
        <h2>Updates</h2>
        <div className="ds-update">
          <p className="ds-update__version">{`${app} runs from its source code here, so it updates with the code.`}</p>
          {said && <p className="ds-update__said">{said}</p>}
          <Button onPress={checkNow} isDisabled={busy}>
            Check now
          </Button>
        </div>
      </>
    );
  }

  return (
    <>
      <h2>Updates</h2>
      <div className="ds-update">
        <p className="ds-update__version">{`${app} ${status.version}`}</p>
        {status.offer && !updatingFrom && !status.by_hand && <p>{`${app} ${status.offer} is ready.`}</p>}
        {status.offer && status.by_hand && (
          <>
            <p>{`${app} ${status.offer} is ready. To update, type this on the computer ${app} runs on:`}</p>
            <code className="ds-update__command">{status.by_hand}</code>
          </>
        )}
        {said && <p className="ds-update__said">{said}</p>}
        {!updatingFrom &&
          !status.by_hand &&
          (status.offer ? (
            <Button variant="primary" onPress={update} isDisabled={busy}>
              {status.restarts ? "Update and restart" : "Open the installer"}
            </Button>
          ) : (
            <Button onPress={checkNow} isDisabled={busy}>
              Check now
            </Button>
          ))}
      </div>
    </>
  );
}
