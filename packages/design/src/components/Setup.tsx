// SPDX-License-Identifier: Apache-2.0
// The setup: what a fresh install shows on the computer itself, in place of the app, until it's finished (the
// first-run setup design, 2026-12-21). Three steps, one at a time: Auto start, Tailscale, then the app's own (its
// folders, its camera), which comes last because it starts work in the background. Each app gives its calls (its
// Auto start and phone routes) and its last step; the last step calls `finish` when it's done.
import { type ReactNode, useState } from "react";
import { getJson, sendJson } from "../http.ts";
import { Button } from "./Button.tsx";
import { Switch } from "./Switch.tsx";
import { type PhoneState, TailscaleSignIn, usePhone } from "./TailscaleSignIn.tsx";
import "./setup.css";

export type SetupState = { finished: boolean };

/** Whether this install's setup is finished (`home_core.setup`). */
export const getSetup = () => getJson<SetupState>("/api/setup");
export const finishSetup = () => sendJson<SetupState>("POST", "/api/setup/finish");

type Props = {
  app: string; // the app's name as people see it
  icon: string; // its icon's address
  setAutoStart: (on: boolean) => Promise<unknown>;
  getPhone: () => Promise<PhoneState>;
  lastTitle: string;
  children: (finish: () => Promise<void>) => ReactNode; // the app's own step
  onFinished: () => void;
};

const STEPS = 3;
const messageOf = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong.");

export function Setup({ app, icon, setAutoStart, getPhone, lastTitle, children, onFinished }: Props) {
  const [step, setStep] = useState(1);
  const back = () => setStep((s) => s - 1);
  const go = () => setStep((s) => s + 1);
  const finish = async () => {
    await finishSetup();
    onFinished();
  };
  const title = step === 1 ? "Auto start" : step === 2 ? "Tailscale" : lastTitle;

  return (
    <main className="ds-setup ds-column">
      <section className="ds-card ds-setup__card">
        <div className="ds-setup__head">
          <img src={icon} alt="" width={48} height={48} />
          <p className="ds-setup__app">{app}</p>
          <p className="ds-muted ds-setup__count">{`Step ${step} of ${STEPS}`}</p>
        </div>
        <h1>{title}</h1>
        {step === 1 && <AutoStartStep app={app} save={setAutoStart} onNext={go} />}
        {step === 2 && <TailscaleStep app={app} getPhone={getPhone} onBack={back} onNext={go} />}
        {step === 3 && (
          <>
            {children(finish)}
            <div className="ds-setup__actions">
              <Button onPress={back}>Back</Button>
            </div>
          </>
        )}
      </section>
    </main>
  );
}

function AutoStartStep({ app, save, onNext }: { app: string; save: Props["setAutoStart"]; onNext: () => void }) {
  const [on, setOn] = useState(true);
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function next() {
    if (problem) return onNext(); // (they've seen it couldn't be saved; Settings can try again later)
    setBusy(true);
    try {
      await save(on);
      onNext();
    } catch (e) {
      setProblem(messageOf(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Switch isSelected={on} onChange={setOn}>
        {`Start ${app} when you log in to this computer`}
      </Switch>
      <p className="ds-muted">
        {`${app} then waits in the background, so your phone can reach it whenever this computer is on. You can change this in Settings.`}
      </p>
      {problem && <p role="alert">{`Auto start couldn't be saved: ${problem}`}</p>}
      <div className="ds-setup__actions">
        <Button variant="primary" isDisabled={busy} onPress={next}>
          {problem ? "Continue anyway" : "Continue"}
        </Button>
      </div>
    </>
  );
}

type TailscaleProps = { app: string; getPhone: Props["getPhone"]; onBack: () => void; onNext: () => void };

function TailscaleStep({ app, getPhone, onBack, onNext }: TailscaleProps) {
  const phone = usePhone(getPhone);
  const ready = phone?.state === "ready";
  const done = ready || phone?.state === "error";
  return (
    <>
      {phone ? (
        <TailscaleSignIn app={app} phone={phone}>
          <p>{`${app} is on your Tailscale network. Your phone can reach it at`}</p>
          <p className="ds-setup__address">{phone.address}</p>
        </TailscaleSignIn>
      ) : (
        <p className="ds-muted">Asking Tailscale…</p>
      )}
      <div className="ds-setup__actions">
        <Button onPress={onBack}>Back</Button>
        {done ? (
          <Button variant="primary" onPress={onNext}>
            Continue
          </Button>
        ) : (
          <Button onPress={onNext}>Later</Button>
        )}
      </div>
      {!done && <p className="ds-muted">Later leaves this for Use on your phone, in the menu.</p>}
    </>
  );
}
