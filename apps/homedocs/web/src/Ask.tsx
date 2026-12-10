// SPDX-License-Identifier: AGPL-3.0-or-later
// Ask: one question, the answer at its level, every quote with its source. The field is homepix's search field
// (its ✕ clears it); once asked it empties for the next question, and the question stands above its answer.
import { Button, SearchField } from "@home/design";
import { type FormEvent, useState } from "react";
import { type Answer, ask } from "./api.ts";

export function Ask({ onAdd }: { onAdd: () => void }) {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<{ question: string; answer: Answer } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e?: FormEvent) {
    e?.preventDefault();
    const asked = question.trim();
    if (!asked || busy) return;
    setBusy(true);
    setError(null);
    setQuestion("");
    try {
      setAnswer({ question: asked, answer: await ask(asked) });
    } catch {
      setQuestion(asked); // (not lost: asked again with Ask)
      setError("Couldn't ask just now. Try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="hd-ask">
      <form onSubmit={submit} className="hd-ask-form">
        <div className="hd-askbox">
          <SearchField
            grows
            label="Ask about your documents"
            placeholder="Ask about your documents"
            value={question}
            onChange={setQuestion}
            onSubmit={() => submit()}
          />
        </div>
        <Button type="submit" variant="primary" isDisabled={busy}>
          {busy ? "Looking…" : "Ask"}
        </Button>
      </form>
      {error && <p role="alert">{error}</p>}
      {answer && (
        <article className="hd-answer">
          <h2 className="hd-asked">{answer.question}</h2>
          <Answered answer={answer.answer} onAdd={onAdd} />
        </article>
      )}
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
      <div className="hd-answer">
        <h3>Your documents don't say.</h3>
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
    <div className="hd-answer">
      <h3>{answer.status === "answered" ? "Answer" : "This may answer it"}</h3>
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
