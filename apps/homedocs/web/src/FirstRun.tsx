// SPDX-License-Identifier: AGPL-3.0-or-later
// The first run: which folders hold your documents (or add them later), the models download (with progress),
// then reading begins.
import { Button, ProgressLine, TextField } from "@home/design";
import { useEffect, useState } from "react";
import { addFolder, firstRunDone, getModels, type ModelsState, startModels } from "./api.ts";

type Step = "folders" | "models" | "reading";

const messageOf = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong.");

export function FirstRun({ onDone }: { onDone: () => void }) {
  const [step, setStep] = useState<Step>("folders");
  const [path, setPath] = useState("");
  const [models, setModels] = useState<ModelsState | null>(null);
  const [error, setError] = useState<string | null>(null);

  const fail = (e: unknown) => setError(messageOf(e));

  async function continueFromFolders() {
    setError(null);
    try {
      if (path.trim()) await addFolder(path.trim());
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
      <main className="first-run">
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
      <main className="first-run">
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
    <main className="first-run">
      <h1>Which folder holds your documents?</h1>
      <p>Type the folder's full path, or skip and add documents later.</p>
      <TextField label="Folder" value={path} onChange={setPath} />
      {error && <p role="alert">{error}</p>}
      <Button variant="primary" onPress={continueFromFolders}>
        {path.trim() ? "Continue" : "Skip for now"}
      </Button>
    </main>
  );
}
