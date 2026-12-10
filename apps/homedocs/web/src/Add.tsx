// SPDX-License-Identifier: AGPL-3.0-or-later
// Add documents: pick files from this device (a phone's files too); each is sent to the Added folder.
import { Button, ProgressLine } from "@home/design";
import { useRef, useState } from "react";
import { type UploadResult, uploadDocument } from "./api.ts";

type Row = { name: string; fraction: number; result?: UploadResult; error?: string };

const WORDS: Record<UploadResult["status"], string> = {
  saved: "Ready to search",
  already_here: "Already here",
  too_large: "Too large",
  unsupported: "Not a kind homedocs reads",
};

export function Add() {
  const [rows, setRows] = useState<Row[]>([]);
  const input = useRef<HTMLInputElement>(null);

  async function addFiles(files: FileList | null) {
    if (!files) return;
    for (const file of Array.from(files)) {
      setRows((r) => [...r, { name: file.name, fraction: 0 }]);
      try {
        const result = await uploadDocument(file, (fraction) =>
          setRows((r) => r.map((row) => (row.name === file.name && !row.result ? { ...row, fraction } : row))),
        );
        setRows((r) => r.map((row) => (row.name === file.name && !row.result ? { ...row, fraction: 1, result } : row)));
      } catch (e) {
        setRows((r) => r.map((row) => (row.name === file.name && !row.result ? { ...row, error: String(e) } : row)));
      }
    }
  }

  return (
    <section className="hd-card">
      <p>
        Choose documents on this device: PDF, Word, Markdown or text. They're kept on the computer HomeDocs runs on.
      </p>
      <Button variant="primary" onPress={() => input.current?.click()}>
        Choose documents
      </Button>
      <input
        ref={input}
        type="file"
        multiple
        hidden
        accept=".pdf,.docx,.md,.markdown,.txt"
        onChange={(e) => {
          addFiles(e.target.files);
          e.target.value = ""; // (the same file again is a new choice)
        }}
      />
      <ul className="hd-uploads">
        {rows.map((row) => (
          <li key={row.name}>
            <p>{row.name}</p>
            {!row.result && !row.error && <ProgressLine label={`Sending ${row.name}`} value={row.fraction * 100} />}
            {row.result && (
              <p>
                {WORDS[row.result.status]}
                {row.result.why ? `: ${row.result.why}` : ""}
              </p>
            )}
            {row.error && <p role="alert">{row.error}</p>}
          </li>
        ))}
      </ul>
    </section>
  );
}
