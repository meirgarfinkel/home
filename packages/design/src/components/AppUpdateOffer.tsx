// SPDX-License-Identifier: Apache-2.0
// The phone app's own version and update, for the Settings page when the page is inside the app (its window has
// HomeAppUpdates); elsewhere it shows nothing. The app checks the releases page and hands the download to Android's
// installer, which asks the person to confirm; its answers come back as "home-app-update" events.
import { useEffect, useRef, useState } from "react";
import { Button } from "./Button.tsx";
import "./update.css";

type Bridge = { version(): string; check(): void; update(): void };
type Answer = { offer: string | null; said: string | null };

const bridge = () => (window as unknown as { HomeAppUpdates?: Bridge }).HomeAppUpdates;

export function AppUpdateOffer({ app }: { app: string }) {
  const [offer, setOffer] = useState<string | null>(null);
  const [said, setSaid] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const asked = useRef(false); // (the first check is quiet: "the newest" is only said after Check now)
  const phone = bridge();

  useEffect(() => {
    const heard = (e: Event) => {
      const answer = (e as CustomEvent<Answer>).detail;
      setOffer(answer.offer);
      if (asked.current) setSaid(answer.said);
      setBusy(false);
    };
    window.addEventListener("home-app-update", heard);
    bridge()?.check();
    return () => window.removeEventListener("home-app-update", heard);
  }, []);

  if (!phone) return null;

  const ask = (what: "check" | "update") => {
    asked.current = true;
    setBusy(true);
    setSaid(null);
    phone[what]();
  };

  return (
    <>
      <h2>{`${app} app`}</h2>
      <div className="ds-update">
        <p className="ds-update__version">{`${app} app ${phone.version()}`}</p>
        {offer && <p>{`${app} app ${offer} is ready.`}</p>}
        {said && <p className="ds-update__said">{said}</p>}
        {offer ? (
          <Button variant="primary" onPress={() => ask("update")} isDisabled={busy}>
            Update
          </Button>
        ) : (
          <Button onPress={() => ask("check")} isDisabled={busy}>
            Check now
          </Button>
        )}
      </div>
    </>
  );
}
