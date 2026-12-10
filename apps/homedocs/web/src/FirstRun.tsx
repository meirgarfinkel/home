// SPDX-License-Identifier: AGPL-3.0-or-later
// The first run: which folders hold your documents (or add them later), then reading begins.
import { Button, TextField } from "@home/design";
import { useState } from "react";
import { addFolder, firstRunDone } from "./api.ts";

export function FirstRun({ onDone }: { onDone: () => void }) {
  const [step, setStep] = useState<"folders" | "reading">("folders");
  const [path, setPath] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function finish() {
    setError(null);
    try {
      if (path.trim()) await addFolder(path.trim());
      await firstRunDone();
      setStep("reading");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong.");
    }
  }

  if (step === "reading") {
    return (
      <main className="first-run">
        <h1>Reading your documents</h1>
        <p>You can ask questions as soon as the first one is read.</p>
        <Button variant="primary" onPress={onDone}>
          Start asking
        </Button>
      </main>
    );
  }
  return (
    <main className="first-run">
      <h1>Which folder holds your documents?</h1>
      <p>Type the folder's full path, or skip and add documents later.</p>
      <TextField label="Folder" value={path} onChange={setPath} />
      {error && <p role="alert">{error}</p>}
      <Button variant="primary" onPress={finish}>
        {path.trim() ? "Continue" : "Skip for now"}
      </Button>
    </main>
  );
}
