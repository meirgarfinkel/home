// SPDX-License-Identifier: Apache-2.0
// The end of every app's Use on your phone page: the address for any browser, with Tailscale's own app and no app of ours.
import "./without-app.css";

export function WithoutApp({ address }: { address: string }) {
  return (
    <div className="ds-without-app">
      <h2>For use without the app</h2>
      <p>
        Download Tailscale and sign in, then open <strong>{address}</strong>
      </p>
    </div>
  );
}
