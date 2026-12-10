// SPDX-License-Identifier: AGPL-3.0-or-later
// Ask: one question, the answer at its level, every quote with its source.
import { Button, TextField } from "@home/design";
import { type FormEvent, useState } from "react";
import { type Answer, ask } from "./api.ts";

export function Ask({ onAdd }: { onAdd: () => void }) {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!question.trim()) return;
    setBusy(true);
    setError(null);
    try {
      setAnswer(await ask(question));
    } catch {
      setError("Couldn't ask just now. Try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="hd-ask">
      <form onSubmit={submit} className="hd-ask-form">
        <TextField label="Ask about your documents" value={question} onChange={setQuestion} />
        <Button type="submit" variant="primary" isDisabled={busy}>
          {busy ? "Looking…" : "Ask"}
        </Button>
      </form>
      {error && <p role="alert">{error}</p>}
      {answer && <Answered answer={answer} onAdd={onAdd} />}
    </section>
  );
}

function Answered({ answer, onAdd }: { answer: Answer; onAdd: () => void }) {
  if (answer.status === "empty") {
    return (
      <div className="hd-card">
        <p>There's nothing to search yet. Add documents, or a folder in Settings.</p>
        <Button variant="primary" onPress={onAdd}>
          Add documents
        </Button>
      </div>
    );
  }
  if (answer.status === "not_found") {
    return (
      <div>
        <h2>Your documents don't say.</h2>
        <p>The closest passages:</p>
        <ul className="hd-quotes">
          {answer.closest.map((c) => (
            <li key={c.passage}>
              <p className="hd-source">
                {c.file}
                {c.where ? `, ${c.where}` : ""}
              </p>
              <p>{c.passage}</p>
            </li>
          ))}
        </ul>
      </div>
    );
  }
  return (
    <div>
      <h2>{answer.status === "answered" ? "The answer" : "This may answer it"}</h2>
      <ul className="hd-quotes">
        {answer.pieces.map((p) => (
          <li key={p.sentence}>
            <p className="hd-source">
              {p.file}
              {p.where ? `, ${p.where}` : ""}
            </p>
            <p>{p.sentence}</p>
          </li>
        ))}
      </ul>
    </div>
  );
}
