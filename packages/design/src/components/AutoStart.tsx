// SPDX-License-Identifier: Apache-2.0
// Auto start, on every app's Settings page on the computer (the tray has the same switch). Started this way, the app
// waits in the tray and opens no window.
import { Switch } from "./Switch.tsx";

type Props = { app: string; isOn: boolean; onChange: (on: boolean) => void; problem?: string | null };

export function AutoStart({ app, isOn, onChange, problem }: Props) {
  return (
    <>
      <h2>Auto start</h2>
      <div className="ds-group">
        <Switch isSelected={isOn} onChange={onChange}>
          {`Start ${app} when you log in to this computer`}
        </Switch>
        {problem && <p role="alert">{problem}</p>}
      </div>
    </>
  );
}
