// SPDX-License-Identifier: AGPL-3.0-or-later
// Move all's preview: what will go to the Trash, which kept photos take details from their extras (and which are
// renamed for a new date), then exactly that, or, if anything changed since, nothing and the new preview.
import { Button, Dialog } from "@home/design";
import { useEffect, useState } from "react";
import { type DupPreview, type Moved, previewDuplicates, StaleDuplicates, trashDuplicates } from "../api.ts";
import { plural } from "./DuplicatesPage.tsx";

type Props = {
  isOpen: boolean;
  onClose: () => void;
  changed: (done: Promise<unknown>) => void;
  onMoved: (result: Moved) => void;
};

export function MoveAllDialog({ isOpen, onClose, changed, onMoved }: Props) {
  const [preview, setPreview] = useState<DupPreview | null>(null);
  const [stale, setStale] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!isOpen) return;
    let live = true;
    setPreview(null);
    setStale(null);
    setFailed(false);
    previewDuplicates()
      .then((p) => live && setPreview(p))
      .catch(() => live && setFailed(true));
    return () => {
      live = false;
    };
  }, [isOpen]);

  const move = () => {
    if (!preview) return;
    setBusy(true);
    const done = trashDuplicates(preview.token);
    changed(done);
    done
      .then((result) => {
        onMoved(result);
        onClose();
      })
      .catch((e) => {
        if (e instanceof StaleDuplicates) {
          setStale(e.message);
          setPreview(e.preview);
        } else setFailed(true);
      })
      .finally(() => setBusy(false));
  };
  const p = preview;
  const taking = p?.details.length ?? 0;
  return (
    <Dialog
      title="Move duplicates to the Trash"
      isOpen={isOpen}
      onOpenChange={(open) => !open && onClose()}
      actions={
        <>
          <Button onPress={onClose}>Cancel</Button>
          <Button variant="primary" isDisabled={!p || p.files === 0 || busy} onPress={move}>
            {p ? `Move ${plural(p.files, "file")} to Trash` : "Move to Trash"}
          </Button>
        </>
      }
    >
      {stale && <p className="hp-dups-stale">{stale}</p>}
      {failed && <p>HomePix isn't answering. Try again in a moment.</p>}
      {!p && !failed && <p>Working out what moves…</p>}
      {p && (
        <div className="hp-dups-preview">
          <p>{`${plural(p.files, "file")} will move to the Trash, from ${plural(p.groups, "group")} of duplicates.`}</p>
          <p>
            {`Each group keeps its marked copy.${
              taking ? ` ${plural(taking, "kept photo")} ${taking === 1 ? "takes" : "take"} details:` : ""
            }`}
          </p>
          {taking > 0 && (
            <ul className="hp-dups-list">
              {p.details.map((d) => (
                <li key={d.keeper}>{`${d.keeper}: ${d.text}`}</li>
              ))}
            </ul>
          )}
          {p.renamed.length > 0 && (
            <ul className="hp-dups-list">
              {p.renamed.map((r) => (
                <li key={r.from}>{`${r.from} is renamed ${r.to}`}</li>
              ))}
            </ul>
          )}
          {!p.exiftool && <p>ExifTool isn't installed, so no details are copied into the kept photos.</p>}
        </div>
      )}
    </Dialog>
  );
}
