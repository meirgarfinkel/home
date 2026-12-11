// SPDX-License-Identifier: AGPL-3.0-or-later
// The bar for what's selected (the multi-select design): it takes the top bar's place while anything is selected.
// ✕ and "N selected", then Share (where Share is; up to 100 at a time), Rotate (exactly one: the owner didn't want
// many turned at once), Download (one as itself, several as one zip) and Delete (more than 20 asks first). Each is
// one change with one Undo in ☰; the selection goes once it's done. Escape clears it too.
import { Bar, Button, Dialog, Pebble } from "@home/design";
import { Download, RotateCw, Share2, Trash2, X } from "lucide-react";
import { useEffect, useState } from "react";
import { deleteItems, getItem, rotateItem } from "../api.ts";
import { canShareMany, shareMany } from "../viewer/share.ts";
import { number } from "./format.ts";
import type { Picked } from "./selection.tsx";

const ASK_ABOVE = 20; // PIX-4.4
const SHARE_MAX = 100;

type Props = {
  picked: Picked;
  onClear: () => void;
  changed: (done: Promise<unknown>) => void; // a change to files (☰ shows it, with Undo)
  onSaid: (text: string) => void; // what couldn't be done, in words
};

const photos = (n: number) => `${number(n)} ${n === 1 ? "photo" : "photos"}`;

export function SelectionBar({ picked, onClear, changed, onSaid }: Props) {
  const ids = [...picked.keys()];
  const body = { ids, fingerprints: ids.map((id) => picked.get(id)!.fingerprint) };
  const one = ids.length === 1 ? ids[0]! : null;
  const [canRotate, setCanRotate] = useState(false);
  const [asking, setAsking] = useState(false);
  const [note, setNote] = useState<string | null>(null);

  useEffect(() => {
    setCanRotate(false);
    if (one === null) return;
    let live = true;
    getItem(one)
      .then((i) => live && setCanRotate(!!i.canRotate))
      .catch(() => {});
    return () => {
      live = false;
    };
  }, [one]);

  useEffect(() => {
    if (!note) return;
    const t = setTimeout(() => setNote(null), 4000);
    return () => clearTimeout(t);
  }, [note]);

  // Escape clears (not when a dialog or the viewer has it: they've taken it already)
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape" || e.defaultPrevented || document.querySelector(".ds-dialog__overlay")) return;
      onClear();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClear]);

  const remove = () => {
    setAsking(false);
    const done = deleteItems(body);
    changed(done);
    done
      .then((r) => {
        if (r.unplugged) onSaid(`${photos(r.unplugged)} couldn't be deleted: their drive is unplugged.`);
        onClear();
      })
      .catch((e) => onSaid(e instanceof Error ? e.message : "The photos couldn't be deleted."));
  };

  const share = () => {
    if (ids.length > SHARE_MAX) return setNote(`Share up to ${SHARE_MAX} photos at a time`);
    setNote(`Getting ${photos(ids.length)}…`);
    shareMany(ids).then((r) => {
      setNote(null);
      if (typeof r === "string") onSaid(r);
    });
  };

  const rotate = () => {
    if (one === null) return;
    const done = rotateItem(one);
    changed(done);
    done.then(onClear).catch((e) => onSaid(e instanceof Error ? e.message : "The photo couldn't be rotated."));
  };

  const download = () => {
    // a form, so the browser saves what comes back as it comes (a big zip is never held in the page)
    const form = document.createElement("form");
    form.method = "POST";
    form.action = "/api/items/download";
    const field = document.createElement("input");
    field.type = "hidden";
    field.name = "picked";
    field.value = JSON.stringify(body);
    form.append(field);
    document.body.append(form);
    form.submit();
    form.remove();
  };

  return (
    <>
      <Bar label="Selection">
        <span className="hp-bar-start hp-select-count">
          <Pebble label="Clear selection" icon={<X />} onPress={onClear} />
          <span>{`${number(ids.length)} selected`}</span>
        </span>
        <span className="hp-bar-end hp-select-actions">
          {/* icons only (the owner, 2026-12-11), as the viewer's row on a phone; their names for screen readers */}
          {canShareMany() && <Pebble label="Share" icon={<Share2 />} onPress={share} />}
          {one !== null && canRotate && <Pebble label="Rotate" icon={<RotateCw />} onPress={rotate} />}
          <Pebble label="Download" icon={<Download />} onPress={download} />
          <Pebble
            label="Delete"
            icon={<Trash2 />}
            onPress={() => (ids.length > ASK_ABOVE ? setAsking(true) : remove())}
          />
        </span>
      </Bar>
      {note && (
        <p className="hp-select-note" role="status">
          {note}
        </p>
      )}
      <Dialog
        title={`Move ${photos(ids.length)} to the Trash?`}
        isOpen={asking}
        onOpenChange={(open) => !open && setAsking(false)}
        actions={
          <>
            <Button onPress={() => setAsking(false)}>Cancel</Button>
            <Button variant="primary" onPress={remove}>
              Move to Trash
            </Button>
          </>
        }
      >
        They go to this computer's Trash. Undo in the menu brings them back.
      </Dialog>
    </>
  );
}
