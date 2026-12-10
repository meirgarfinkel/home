// SPDX-License-Identifier: AGPL-3.0-or-later
// Use on your phone (on the computer only), as HomePix's: HomeDocs signs into Tailscale once (built in, nothing to
// install, ADR 0017); then two QR codes: get the HomeDocs app, and connect it (the app scans the computer's
// address; its own Tailscale is built in too).
import { Button, ProgressLine } from "@home/design";
import { useEffect, useState } from "react";
import { getPhone, type PhoneState } from "./api.ts";

const POLL_MS = 2000;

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

  return <section className="hd-card">{phone && <PhoneStep phone={phone} />}</section>;
}

function PhoneStep({ phone }: { phone: PhoneState }) {
  switch (phone.state) {
    case "needs-login":
      return (
        <>
          <p>
            HomeDocs joins your Tailscale network so your phone can reach it from anywhere, and nobody else can. Sign in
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
        <ol className="hd-steps">
          <li>
            <h2>1. Get the HomeDocs app</h2>
            <p>Scan this with your phone's camera and install the app.</p>
            <img className="hd-qr" src="/api/qr?for=app" alt="QR code: get the HomeDocs app" />
          </li>
          <li>
            <h2>2. Scan this with the HomeDocs app</h2>
            <p>Open the app, sign in with Tailscale, then scan this code.</p>
            <img className="hd-qr" src="/api/qr?for=connect" alt="QR code: connect the HomeDocs app" />
            <p className="hd-muted">
              Already have Tailscale's own app on the phone? Open {phone.address} in its browser.
            </p>
          </li>
        </ol>
      );
    case "error":
      return (
        <>
          <p>{phone.message}</p>
          <p className="hd-muted">HomeDocs still works on this computer.</p>
        </>
      );
    default:
      return <ProgressLine label="Connecting to Tailscale…" />;
  }
}
