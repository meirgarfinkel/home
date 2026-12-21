// SPDX-License-Identifier: AGPL-3.0-or-later
// Use on your phone (on the computer only), as HomePix's: HomeView signs into Tailscale once (built in, nothing to
// install, ADR 0017); then two QR codes: get the HomeView app, and connect it (the app scans the computer's
// address; its own Tailscale is built in too).
import { TailscaleSignIn, usePhone, WithoutApp } from "@home/design";
import { getPhone } from "./api.ts";

export function Phone() {
  const phone = usePhone(getPhone);
  return (
    <section className="ds-card">
      {phone && (
        <TailscaleSignIn app="HomeView" phone={phone}>
          <ol className="hv-steps">
            <li>
              <h2>1. Get the HomeView app</h2>
              <p>Scan this with your phone's camera and install the app.</p>
              <img className="ds-qr" src="/api/qr?for=app" alt="QR code: get the HomeView app" />
            </li>
            <li>
              <h2>2. Scan this with the HomeView app</h2>
              <p>Open the app, sign in with Tailscale, then scan this code.</p>
              <img className="ds-qr" src="/api/qr?for=connect" alt="QR code: connect the HomeView app" />
            </li>
          </ol>
          {phone.address && <WithoutApp address={phone.address} />}
        </TailscaleSignIn>
      )}
    </section>
  );
}
