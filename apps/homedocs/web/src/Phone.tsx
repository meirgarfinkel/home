// SPDX-License-Identifier: AGPL-3.0-or-later
// Use on your phone (on the computer only): HomeDocs signs into Tailscale once (built in, nothing to install on
// the computer, ADR 0017), then shows its address as a QR code for the phone's camera.
import { Button, ProgressLine } from "@home/design";
import { useEffect, useState } from "react";
import { getPhone, type PhoneState, TAILNET_QR } from "./api.ts";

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
        <>
          <h2>Scan this with your phone's camera</h2>
          <img className="hd-qr" src={TAILNET_QR} alt="QR code: HomeDocs' address for your phone" />
          <p className="hd-address">{phone.address}</p>
          <p className="hd-muted">Your phone needs to be on the same Tailscale network.</p>
        </>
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
