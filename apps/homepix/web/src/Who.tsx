// SPDX-License-Identifier: AGPL-3.0-or-later
// Who is using homepix: the computer's owner, or someone on the tailnet.
import type { Me } from "./api.ts";

export function Who({ me }: { me: Me }) {
  if (me.kind === "owner") {
    return (
      <section className="hp-card">
        <h1>This computer</h1>
        <p className="hp-muted">You're using homepix on the computer it runs on.</p>
      </section>
    );
  }
  return (
    <section className="hp-card">
      <h1>Signed in as {me.name ?? me.login ?? "someone on your Tailscale network"}</h1>
      {me.device && <p className="hp-muted">on {me.device}</p>}
    </section>
  );
}
