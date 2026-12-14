// SPDX-License-Identifier: AGPL-3.0-or-later
// A "tell me about" list: what the documents say about a subject, by document (the owner, 2026-12-12), each
// document's name opening it and its lines under it.
import type { About } from "./api.ts";
import { Source } from "./Source.tsx";

export function AboutList({ about }: { about: About }) {
  return (
    <section className="hd-about" aria-label={`What your documents say about ${about.subject}`}>
      <h3>What your documents say about {about.subject}</h3>
      <ul className="hd-about__files">
        {about.files.map((f) => (
          <li key={f.file_id}>
            <Source place={{ ...f, where: "" }} />
            <ul className="hd-lines">
              {f.lines.map((line) => (
                <li key={line.passage_id} className="hd-line">
                  <p>
                    {line.sentence}
                    {line.where && <span className="hd-muted">{` (${line.where})`}</span>}
                  </p>
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ul>
    </section>
  );
}
