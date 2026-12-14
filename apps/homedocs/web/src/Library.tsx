// SPDX-License-Identifier: AGPL-3.0-or-later
// The library, at the top of Settings: how many documents are read, and the ones that couldn't be, with the reason.
import { useEffect, useState } from "react";
import { getLibrary, type Library as LibraryState } from "./api.ts";

export function Library() {
  const [lib, setLib] = useState<LibraryState | null>(null);

  useEffect(() => {
    getLibrary()
      .then(setLib)
      .catch(() => setLib(null));
  }, []);

  if (!lib) return <p className="hd-muted">Loading…</p>;
  return (
    <>
      <h2>Documents</h2>
      <div className="ds-group">
        <p>
          {lib.files.indexed} documents ready, {lib.passages} passages.
          {lib.files.pending > 0 && ` ${lib.files.pending} waiting to be read.`}
          {lib.files.offline > 0 && ` ${lib.files.offline} on a drive that isn't connected.`}
        </p>
        {lib.unreadable.length > 0 && (
          <>
            <h3>Couldn't be read</h3>
            <ul>
              {lib.unreadable.map((f) => (
                <li key={f.path}>
                  <p>{f.name}</p>
                  <p className="hd-muted">{f.why}</p>
                </li>
              ))}
            </ul>
          </>
        )}
      </div>
    </>
  );
}
