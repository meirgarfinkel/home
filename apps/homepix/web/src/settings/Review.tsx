// SPDX-License-Identifier: AGPL-3.0-or-later
// Review (PIX-9.9): what an ask-first import found, as thumbnails, each ticked, with where it will go under it.
// Untick to leave one for next time; Import or Cancel.
import { Button, Checkbox, Dialog } from "@home/design";
import { useEffect, useState } from "react";
import { cancelReview, getReview, type ImportInfo, importReviewed, type ReviewFile, reviewThumb } from "../api.ts";

type Props = { imp: ImportInfo; onClose: () => void; onDone: () => void };

export function Review({ imp, onClose, onDone }: Props) {
  const [files, setFiles] = useState<ReviewFile[] | null>(null);
  const [unticked, setUnticked] = useState<Set<string>>(new Set());
  const [said, setSaid] = useState<string | null>(null);
  useEffect(() => {
    getReview(imp.id)
      .then((r) => setFiles(r.files))
      .catch(() => setSaid("HomePix couldn't show what's new. Try again."));
  }, [imp.id]);

  const toggle = (path: string, on: boolean) =>
    setUnticked((was) => {
      const next = new Set(was);
      if (on) next.delete(path);
      else next.add(path);
      return next;
    });
  const ticked = (files ?? []).length - unticked.size;

  const run = async () => {
    try {
      await importReviewed(imp.id, [...unticked]);
      onDone();
      onClose();
    } catch {
      setSaid("HomePix couldn't import them. Try again.");
    }
  };
  const cancel = () => {
    cancelReview(imp.id)
      .catch(() => {})
      .finally(() => {
        onDone();
        onClose();
      });
  };

  return (
    <Dialog
      title={`Review ${imp.name}`}
      isOpen
      onOpenChange={(open) => !open && onClose()}
      actions={
        <>
          <Button onPress={cancel}>Cancel</Button>
          <Button variant="primary" isDisabled={!files || ticked === 0} onPress={run}>
            {`Import ${ticked}`}
          </Button>
        </>
      }
    >
      <div className="hp-review">
        {files?.map((f) => (
          <Checkbox key={f.path} isSelected={!unticked.has(f.path)} onChange={(on) => toggle(f.path, on)}>
            <span className="hp-review-file">
              <img src={reviewThumb(imp.id, f.path)} alt={f.path.split("/").pop()} loading="lazy" />
              <span className="hp-muted">{f.goesTo}</span>
            </span>
          </Checkbox>
        ))}
      </div>
      {files && files.length === 0 && <p>Nothing new is waiting.</p>}
      {said && <p>{said}</p>}
    </Dialog>
  );
}
