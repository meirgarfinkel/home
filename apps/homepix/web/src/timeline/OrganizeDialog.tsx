// SPDX-License-Identifier: AGPL-3.0-or-later
// Organize library's preview (PIX-3.2): what would be renamed, moved to a year folder or to Unsorted, a few of
// the changes, then Organize: one change, undone from ☰ like any other.
import { Button, Dialog } from "@home/design";
import { useEffect, useState } from "react";
import { type OrganizePreview, organizeLibrary, previewOrganize } from "../api.ts";
import { number } from "./format.ts";

type Props = {
  isOpen: boolean;
  onClose: () => void;
  changed: (done: Promise<unknown>) => void;
};

export function OrganizeDialog({ isOpen, onClose, changed }: Props) {
  const [preview, setPreview] = useState<OrganizePreview | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!isOpen) return;
    let live = true;
    setPreview(null);
    setProblem(null);
    previewOrganize()
      .then((p) => live && setPreview(p))
      .catch(() => live && setProblem("HomePix isn't answering. Try again in a moment."));
    return () => {
      live = false;
    };
  }, [isOpen]);

  const organize = () => {
    setBusy(true);
    const done = organizeLibrary();
    changed(done);
    done
      .then(onClose)
      .catch((e) => setProblem(e instanceof Error ? e.message : "The library couldn't be organized."))
      .finally(() => setBusy(false));
  };
  const p = preview;
  const files = p ? `${number(p.files)} ${p.files === 1 ? "file" : "files"}` : "";
  return (
    <Dialog
      title="Organize library"
      isOpen={isOpen}
      onOpenChange={(open) => !open && onClose()}
      actions={
        <>
          <Button onPress={onClose}>{p && p.files === 0 ? "Close" : "Cancel"}</Button>
          {p && p.files > 0 && (
            <Button variant="primary" isDisabled={busy} onPress={organize}>
              {`Organize ${files}`}
            </Button>
          )}
        </>
      }
    >
      {problem && <p>{problem}</p>}
      {!p && !problem && <p>Working out what changes…</p>}
      {p && p.files === 0 && <p>Everything is already organized.</p>}
      {p && (p.reading ?? 0) > 0 && (
        <p>{`HomePix is still adding ${number(p.reading ?? 0)} ${p.reading === 1 ? "photo" : "photos"}: they're left as they are until next time.`}</p>
      )}
      {p && p.files > 0 && (
        <div className="hp-organize">
          <p>
            Each file is named by when it was taken, like 2022_04_01_07_32_31.jpg, in its year's folder. Files with no
            date go to Unsorted, keeping their names.
          </p>
          <ul className="hp-organize__list">
            {p.renamed > 0 && (
              <li>{`${number(p.renamed)} renamed in ${p.renamed === 1 ? "its" : "their"} year folder`}</li>
            )}
            {p.moved > 0 && <li>{`${number(p.moved)} moved to ${p.moved === 1 ? "its" : "their"} year folder`}</li>}
            {p.unsorted > 0 && <li>{`${number(p.unsorted)} with no date moved to Unsorted`}</li>}
          </ul>
          <p>For example:</p>
          <ul className="hp-organize__list">
            {p.examples.map((x) => (
              <li key={x.from}>{`${x.from} → ${x.to}`}</li>
            ))}
          </ul>
        </div>
      )}
    </Dialog>
  );
}
