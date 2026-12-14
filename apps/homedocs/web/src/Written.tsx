// SPDX-License-Identifier: AGPL-3.0-or-later
// The written answer: written by the chat model from the quotes only, under them and labelled "In short", never instead of them. While it
// comes it's the text so far; once done, a sentence nothing in the quotes backs is muted, with a note in words.
import type { Sentence } from "./api.ts";

export function Written({ label, text, sentences }: { label: string; text: string; sentences: Sentence[] | null }) {
  return (
    <section className="hd-written" aria-label={label}>
      <p className="hd-written__label">{label}</p>
      <p className="hd-written__text">{sentences ? <Checked text={text} sentences={sentences} /> : text}</p>
    </section>
  );
}

function Checked({ text, sentences }: { text: string; sentences: Sentence[] }) {
  const out: React.ReactNode[] = [];
  let at = 0;
  for (const s of sentences) {
    if (s.start > at) out.push(text.slice(at, s.start));
    const said = text.slice(s.start, s.end);
    out.push(
      s.checked && !s.backed ? (
        <span key={s.start} className="hd-unbacked">
          {said} <span className="hd-unbacked__note">(not found in your documents)</span>
        </span>
      ) : (
        said
      ),
    );
    at = s.end;
  }
  if (at < text.length) out.push(text.slice(at));
  return <>{out}</>;
}
