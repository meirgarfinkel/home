// SPDX-License-Identifier: AGPL-3.0-or-later
// homedocs' page: the first run until the folders are chosen; then Ask, Add, Library and Settings.
import { Button } from "@home/design";
import { useEffect, useState } from "react";
import { Add } from "./Add.tsx";
import { Ask } from "./Ask.tsx";
import { getStatus, type Status } from "./api.ts";
import { FirstRun } from "./FirstRun.tsx";
import { Library } from "./Library.tsx";
import { Settings } from "./Settings.tsx";

type Tab = "ask" | "add" | "library" | "settings";
const TABS: [Tab, string][] = [
  ["ask", "Ask"],
  ["add", "Add documents"],
  ["library", "Library"],
  ["settings", "Settings"],
];

export function App() {
  const [status, setStatus] = useState<Status | null>(null);
  const [tab, setTab] = useState<Tab>("ask");

  useEffect(() => {
    getStatus()
      .then(setStatus)
      .catch(() => setStatus({ first_run_done: true, tailnet_url: null }));
  }, []);

  if (!status) return null;
  if (!status.first_run_done) return <FirstRun onDone={() => setStatus({ ...status, first_run_done: true })} />;

  return (
    <div className="app">
      <header className="app-head">
        <h1>HomeDocs</h1>
        {status.tailnet_url && <p className="app-sub">On your phone: {status.tailnet_url}</p>}
      </header>
      <main className="app-main">
        {tab === "ask" && <Ask />}
        {tab === "add" && <Add />}
        {tab === "library" && <Library />}
        {tab === "settings" && <Settings />}
      </main>
      <nav className="app-tabs" aria-label="Pages">
        {TABS.map(([key, label]) => (
          <Button
            key={key}
            variant={tab === key ? "primary" : "plain"}
            aria-current={tab === key ? "page" : undefined}
            onPress={() => setTab(key)}
          >
            {label}
          </Button>
        ))}
      </nav>
    </div>
  );
}
