// SPDX-License-Identifier: AGPL-3.0-or-later
// Use on your phone: sign homepix into Tailscale, then two QR codes: get the HomePix app, and pair it (the app
// scans a one-time code; the phone app design, 2026-12-03). The code is made fresh each time its QR loads, so
// it's reloaded before it runs out and after a phone pairs. Below them, the address for another computer's browser.
import { Button, ProgressLine } from "@home/design";
import { useEffect, useRef, useState } from "react";
import { getPaired, getPhone, type PhoneState } from "./api.ts";

const POLL_MS = 2000;
const NEW_CODE_MS = 9 * 60_000; // (a code is good for 10 minutes)

export function Phone() {
  const [phone, setPhone] = useState<PhoneState | null>(null);

  useEffect(() => {
    let live = true;
    const load = () =>
      getPhone()
        .then((p) => live && setPhone(p))
        .catch(() => {});
    load();
    const timer = setInterval(load, POLL_MS);
    return () => {
      live = false;
      clearInterval(timer);
    };
  }, []);

  return (
    <div className="hp-phone ds-column">
      <section className="ds-card">{phone && <PhoneStep phone={phone} />}</section>
    </div>
  );
}

function PhoneStep({ phone }: { phone: PhoneState }) {
  switch (phone.state) {
    case "needs-login":
      return (
        <>
          <p>
            HomePix joins your Tailscale network so your phone can reach it from anywhere, and nobody else can. Sign in
            with your Tailscale account. If you don't have one, signing in with Google, Apple, Microsoft or GitHub makes
            one.
          </p>
          <Button variant="primary" onPress={() => window.open(phone.signInUrl ?? "", "_blank", "noopener")}>
            Sign in with Tailscale
          </Button>
        </>
      );
    case "ready":
      return (
        <>
          <Pairing />
          {phone.address && <OtherComputer address={phone.address} />}
        </>
      );
    case "error":
      return (
        <>
          <p>{phone.message}</p>
          <p className="hp-muted">HomePix still works on this computer.</p>
        </>
      );
    default:
      return <ProgressLine label="Connecting to Tailscale…" />;
  }
}

/** A laptop has no app to pair: its browser opens HomePix's tailnet address, through Tailscale's own app. */
function OtherComputer({ address }: { address: string }) {
  return (
    <div className="hp-elsewhere">
      <h2>On another computer</h2>
      <p>Install Tailscale there, sign in with the same account, then open this address in its browser:</p>
      <p className="hp-address">{address}</p>
    </div>
  );
}

function Pairing() {
  const [round, setRound] = useState(0); // (each new round loads a new code)
  const [paired, setPaired] = useState<string | null>(null);
  const seen = useRef<number | null | undefined>(undefined); // the newest phone when the page opened

  useEffect(() => {
    let live = true;
    const check = () =>
      getPaired()
        .then((p) => {
          if (!live) return;
          const id = p?.id ?? null;
          if (seen.current === undefined) seen.current = id;
          else if (id !== seen.current && p) {
            seen.current = id;
            setPaired(p.name);
            setRound((r) => r + 1);
          }
        })
        .catch(() => {});
    check();
    const poll = setInterval(check, POLL_MS);
    const renew = setInterval(() => setRound((r) => r + 1), NEW_CODE_MS);
    return () => {
      live = false;
      clearInterval(poll);
      clearInterval(renew);
    };
  }, []);

  return (
    <ol className="hp-steps">
      <li>
        <h2>1. Get the HomePix app</h2>
        <p>Scan this with your phone's camera and install the app.</p>
        <img className="ds-qr" src="/api/qr?for=app" alt="QR code: get the HomePix app" />
        <p className="hp-muted">On iPhone, the app is installed from a Mac for now.</p>
      </li>
      <li>
        <h2>2. Scan this with the HomePix app</h2>
        <p>Open the app, sign in with Tailscale, then scan this code.</p>
        <img className="ds-qr" src={`/api/qr?for=pair&n=${round}`} alt="QR code: pair this phone" />
        {paired && <p>Paired with {paired}. Its photos will arrive in your library.</p>}
      </li>
    </ol>
  );
}
