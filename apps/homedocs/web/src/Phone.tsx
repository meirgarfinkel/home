// SPDX-License-Identifier: AGPL-3.0-or-later
// Use on your phone (on the computer only), as HomePix's: HomeDocs signs into Tailscale once (built in, nothing to
// install, ADR 0017); then two QR codes: get the HomeDocs app, and connect it (the app scans the computer's
// address; its own Tailscale is built in too).
import { TailscaleSignIn, usePhone, WithoutApp } from "@home/design";
import { getPhone } from "./api.ts";

export function Phone() {
  const phone = usePhone(getPhone);
  return (
    <section className="ds-card">
      {phone && (
        <TailscaleSignIn app="HomeDocs" phone={phone}>
          <ol className="hd-steps">
            <li>
              <h2>1. Get the HomeDocs app</h2>
              <p>Scan this with your phone's camera and install the app.</p>
              <img className="ds-qr" src="/api/qr?for=app" alt="QR code: get the HomeDocs app" />
            </li>
            <li>
              <h2>2. Scan this with the HomeDocs app</h2>
              <p>Open the app, sign in with Tailscale, then scan this code.</p>
              <img className="ds-qr" src="/api/qr?for=connect" alt="QR code: connect the HomeDocs app" />
            </li>
          </ol>
          {phone.address && <WithoutApp address={phone.address} />}
        </TailscaleSignIn>
      )}
    </section>
  );
}
