// SPDX-License-Identifier: AGPL-3.0-or-later
// Ask: a conversation. Each question stands above its answer: the quotes at once (the answer of record), then,
// as they come (/api/more), the quotes for each further part of the question, a "tell me about" list, and the
// written answer, labelled "In short". Newest at the bottom; the field stays docked at the window's bottom,
// before and after an answer (the owner, 2026-12-14: it shouldn't move), as a chat page's; a follow-up sends the
// earlier questions. A new question stops the old one's rest; "New conversation" starts over.
import { Button, SearchField } from "@home/design";
import { SendHorizontal } from "lucide-react";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { AboutList } from "./AboutList.tsx";
import { type About, type Answer, ask, type MoreEvent, more, type Piece, type Sentence, type Turn } from "./api.ts";
import { Source } from "./Source.tsx";
import { Written } from "./Written.tsx";

type Exchange = {
  id: number;
  question: string;
  answer: Answer | null;
  parts: { part: string; pieces: Piece[] }[];
  about: About | null;
  text: string | null;
  sentences: Sentence[] | null;
  nothing: string | null;
  off: string | null;
  writing: boolean;
};

let nextId = 1;

export function Ask({ onAdd }: { onAdd: () => void }) {
  const [question, setQuestion] = useState("");
  const [turns, setTurns] = useState<Exchange[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const running = useRef<AbortController | null>(null);
  const last = useRef<HTMLElement | null>(null);

  useEffect(() => () => running.current?.abort(), []);
  useEffect(() => {
    if (turns.length) last.current?.scrollIntoView?.({ block: "nearest" });
  }, [turns.length]);

  const update = (id: number, change: (t: Exchange) => Partial<Exchange>) =>
    setTurns((all) => all.map((t) => (t.id === id ? { ...t, ...change(t) } : t)));

  async function submit(e?: FormEvent) {
    e?.preventDefault();
    const asked = question.trim();
    if (!asked || busy) return;
    running.current?.abort();
    const control = new AbortController();
    running.current = control;
    const history: Turn[] = turns
      .filter((t) => t.answer)
      .map((t) => ({ question: t.question, passage_ids: t.answer?.passage_ids ?? [] }));
    setBusy(true);
    setError(null);
    setQuestion("");
    let answer: Answer;
    try {
      answer = await ask(asked, history);
    } catch {
      setQuestion(asked); // (not lost: asked again with Ask)
      setError("Couldn't ask just now. Try again.");
      setBusy(false);
      return;
    }
    setBusy(false);
    if (control.signal.aborted) return;
    const id = nextId++;
    const writing = answer.status !== "empty";
    setTurns((all) => [
      ...all.map((t) => ({ ...t, writing: false })),
      {
        id,
        question: asked,
        answer,
        parts: [],
        about: answer.about,
        text: null,
        sentences: null,
        nothing: null,
        off: null,
        writing,
      },
    ]);
    if (!writing) return;
    const onEvent = (ev: MoreEvent) => {
      if (control.signal.aborted) return;
      if (ev.type === "part") update(id, (t) => ({ parts: [...t.parts, { part: ev.part, pieces: ev.pieces }] }));
      else if (ev.type === "about") update(id, () => ({ about: ev.list }));
      else if (ev.type === "text") update(id, () => ({ text: ev.text }));
      else if (ev.type === "done") update(id, () => ({ text: ev.text, sentences: ev.sentences, writing: false }));
      else if (ev.type === "nothing") update(id, () => ({ nothing: ev.subject, writing: false }));
      else if (ev.type === "off") update(id, () => ({ off: ev.why, writing: false }));
    };
    try {
      await more({ question: asked, history, quoted: answer.passage_ids }, onEvent, control.signal);
    } catch {
      if (!control.signal.aborted)
        update(id, () => ({ off: "The written answer stopped. Ask again to try once more." }));
    } finally {
      if (!control.signal.aborted) update(id, () => ({ writing: false }));
    }
  }

  function startOver() {
    running.current?.abort();
    setTurns([]);
    setError(null);
  }

  return (
    <section className="hd-ask">
      <div className="hd-conversation">
        {turns.map((t, i) => (
          <article
            key={t.id}
            className="hd-answer"
            ref={(el) => {
              if (i === turns.length - 1) last.current = el;
            }}
          >
            <h2 className="hd-asked">{t.question}</h2>
            <Exchanged turn={t} onAdd={onAdd} />
          </article>
        ))}
        {busy && (
          <p className="hd-muted" role="status">
            Looking…
          </p>
        )}
        {error && <p role="alert">{error}</p>}
      </div>
      <div className="hd-dock">
        {turns.length > 0 && (
          <button type="button" className="hd-textbutton hd-dock__new" onClick={startOver}>
            New conversation
          </button>
        )}
        <form onSubmit={submit} className="hd-ask-form">
          <div className="hd-askbox">
            <SearchField
              grows
              label="Ask about your documents"
              placeholder={turns.length ? "Ask a follow-up" : "Ask about your documents"}
              value={question}
              onChange={setQuestion}
              onSubmit={() => submit()}
              end={
                // a round send button inside the field (the owner, 2026-12-11: no big Ask button)
                <button type="submit" className="hd-send" aria-label="Ask" disabled={busy || !question.trim()}>
                  <SendHorizontal aria-hidden="true" fill="currentColor" strokeWidth={1.5} />
                </button>
              }
            />
          </div>
        </form>
      </div>
    </section>
  );
}

function Exchanged({ turn, onAdd }: { turn: Exchange; onAdd: () => void }) {
  const writing = turn.writing && (
    <p className="hd-muted" role="status">
      Writing…
    </p>
  );
  const off = turn.off && <p className="hd-muted">{turn.off}</p>;
  if (turn.about) {
    return (
      <>
        {turn.text && <Written label="In short" text={turn.text} sentences={turn.sentences} />}
        {writing}
        {off}
        <AboutList about={turn.about} />
      </>
    );
  }
  return (
    <>
      {turn.nothing ? (
        <p>Your documents don't say anything about {turn.nothing}.</p>
      ) : (
        turn.answer && <Answered answer={turn.answer} onAdd={onAdd} />
      )}
      {turn.parts.map((p) => (
        <div key={p.part} className="hd-part">
          <h3>{p.part}</h3>
          <Quotes pieces={p.pieces} />
        </div>
      ))}
      {turn.text && <Written label="In short" text={turn.text} sentences={turn.sentences} />}
      {writing}
      {off}
    </>
  );
}

function Quotes({ pieces }: { pieces: Piece[] }) {
  return (
    <ul className="hd-quotes">
      {pieces.map((p) => (
        <li key={p.passage_id ?? p.sentence}>
          <Source place={p} />
          <p>{p.sentence}</p>
        </li>
      ))}
    </ul>
  );
}

function Answered({ answer, onAdd }: { answer: Answer; onAdd: () => void }) {
  if (answer.status === "empty") {
    return (
      <div className="ds-card">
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
              <Source place={c} />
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
      <Quotes pieces={answer.pieces} />
    </div>
  );
}
