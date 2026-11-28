// SPDX-License-Identifier: AGPL-3.0-or-later
// Use on your phone: sign homepix into Tailscale, then two QR codes (ADR 0011's setup flow).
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

  return (
    <section className="hp-card">
      <h1>Use on your phone</h1>
      {phone && <PhoneStep phone={phone} />}
    </section>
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
        <ol className="hp-steps">
          <li>
            <h2>1. Install Tailscale on your phone</h2>
            <p>Scan this with your phone's camera, install Tailscale, and sign in with the same account.</p>
            <img className="hp-qr" src="/api/qr?for=tailscale" alt="QR code: install Tailscale" />
          </li>
          <li>
            <h2>2. Open HomePix on your phone</h2>
            <p>With Tailscale on, scan this or type the address:</p>
            <p className="hp-address">{phone.address}</p>
            <img className="hp-qr" src="/api/qr?for=address" alt="QR code: open HomePix" />
            <p className="hp-muted">Then choose Add to Home Screen in your browser's menu.</p>
          </li>
        </ol>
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
