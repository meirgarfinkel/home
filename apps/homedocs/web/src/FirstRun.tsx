// SPDX-License-Identifier: AGPL-3.0-or-later
// The first run: which folders hold your documents (or add them later), the models download (with progress),
// then reading begins.
import { Button, ProgressLine } from "@home/design";
import { useEffect, useState } from "react";
import { firstRunDone, getModels, type ModelsState, pickFolder, startModels } from "./api.ts";

type Step = "folders" | "models" | "reading";

const messageOf = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong.");

export function FirstRun({ onDone }: { onDone: () => void }) {
  const [step, setStep] = useState<Step>("folders");
  const [folders, setFolders] = useState<string[]>([]);
  const [models, setModels] = useState<ModelsState | null>(null);
  const [error, setError] = useState<string | null>(null);

  const fail = (e: unknown) => setError(messageOf(e));

  async function chooseFolder() {
    setError(null);
    try {
      const r = await pickFolder();
      if (r.result === "unavailable") setError(r.message);
      setFolders(r.folders);
    } catch (e) {
      fail(e);
    }
  }

  async function continueFromFolders() {
    setError(null);
    try {
      setStep("models");
      setModels(await startModels());
    } catch (e) {
      fail(e);
    }
  }

  // While the models download, ask for progress every half second; the download is a background job.
  useEffect(() => {
    if (step !== "models") return;
    const failWith = (e: unknown) => setError(messageOf(e));
    const timer = setInterval(() => {
      getModels()
        .then((m) => {
          setModels(m);
          if (m.state === "done") {
            clearInterval(timer);
            setStep("reading");
            firstRunDone().catch(failWith);
          } else if (m.state === "error") {
            clearInterval(timer);
          }
        })
        .catch(failWith);
    }, 500);
    return () => clearInterval(timer);
  }, [step]);

  if (step === "reading") {
    return (
      <main className="hd-first-run">
        <h1>Reading your documents</h1>
        <p>You can ask questions as soon as the first one is read.</p>
        <Button variant="primary" onPress={onDone}>
          Start asking
        </Button>
      </main>
    );
  }
  if (step === "models") {
    const percent = models && models.total > 0 ? (models.done / models.total) * 100 : 0;
    return (
      <main className="hd-first-run">
        <h1>Getting the models</h1>
        <p>These are downloaded once, about {models ? Math.round(models.total / 1e6) : "…"} MB. Keep this page open.</p>
        <ProgressLine label="Downloading the models" value={percent} />
        {models?.state === "error" && (
          <>
            <p role="alert">{models.error}</p>
            <Button variant="primary" onPress={() => startModels().then(setModels).catch(fail)}>
              Try again
            </Button>
          </>
        )}
        {error && <p role="alert">{error}</p>}
      </main>
    );
  }
  return (
    <main className="hd-first-run">
      <img src="/homedocs-icon.svg" alt="" width={72} height={72} />
      <h1>Which folders hold your documents?</h1>
      <p>HomeDocs reads them to answer your questions. It never changes them.</p>
      {folders.length > 0 && (
        <ul className="hd-chosen">
          {folders.map((f) => (
            <li key={f}>{f}</li>
          ))}
        </ul>
      )}
      <Button onPress={chooseFolder}>{folders.length ? "Add another folder" : "Choose a folder"}</Button>
      {error && <p role="alert">{error}</p>}
      <Button variant="primary" onPress={continueFromFolders}>
        {folders.length ? "Continue" : "Skip for now"}
      </Button>
    </main>
  );
}
