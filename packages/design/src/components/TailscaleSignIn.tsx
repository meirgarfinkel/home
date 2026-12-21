// SPDX-License-Identifier: Apache-2.0
// Signing an app into Tailscale (ADR 0017), the same on every app's Use on your phone page and in its setup: why,
// and the sign-in button; Connecting while the helper starts; what went wrong; and, once it's on the tailnet,
// whatever the page puts there (its QR codes, the setup's address).
import { type ReactNode, useEffect, useState } from "react";
import { Button } from "./Button.tsx";
import { ProgressLine } from "./ProgressLine.tsx";
import "./setup.css";

/** Where the app is with Tailscale, as its `/api/phone` says (`home_core.helper.phone_view`). */
export type PhoneState = {
  state: string; // "needs-login", "ready", "error", or still starting
  signInUrl: string | null;
  address: string | null;
  message: string | null;
};

/** `/api/phone`, asked every `everyMs` so the page moves on by itself once the person signs in. */
export function usePhone(get: () => Promise<PhoneState>, everyMs = 2000): PhoneState | null {
  const [phone, setPhone] = useState<PhoneState | null>(null);
  useEffect(() => {
    let live = true;
    const load = () =>
      get()
        .then((p) => live && setPhone(p))
        .catch(() => {});
    load();
    const timer = setInterval(load, everyMs);
    return () => {
      live = false;
      clearInterval(timer);
    };
  }, [get, everyMs]);
  return phone;
}

type Props = { app: string; phone: PhoneState; children: ReactNode };

export function TailscaleSignIn({ app, phone, children }: Props) {
  switch (phone.state) {
    case "needs-login":
      return (
        <>
          <p>
            {app} joins your Tailscale network so your phone can reach it from anywhere, and nobody else can. Sign in
            with your Tailscale account. If you don't have one, signing in with Google, Apple, Microsoft or GitHub makes
            one.
          </p>
          <Button variant="primary" onPress={() => window.open(phone.signInUrl ?? "", "_blank", "noopener")}>
            Sign in with Tailscale
          </Button>
        </>
      );
    case "ready":
      return <>{children}</>;
    case "error":
      return (
        <>
          <p>{phone.message}</p>
          <p className="ds-muted">{app} still works on this computer.</p>
        </>
      );
    default:
      return <ProgressLine label="Connecting to Tailscale…" />;
  }
}
