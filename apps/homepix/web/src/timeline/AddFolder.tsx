// SPDX-License-Identifier: AGPL-3.0-or-later
// Add folder: opens the computer's own folder window (the owner's choice), then says what happened.
import { Button } from "@home/design";
import { useState } from "react";
import { type PickResult, pickFolder } from "../api.ts";

function said(r: PickResult): string | null {
  switch (r.result) {
    case "added":
      return `${r.label} added. HomePix is indexing it now.`;
    case "already":
      return `That folder is already in HomePix (${r.label}).`;
    case "overlaps":
      return `That folder overlaps ${r.label}, which is already in HomePix.`;
    case "hidden":
      return "HomePix doesn't add hidden folders (names starting with a dot).";
    case "unavailable":
      return r.message;
    default:
      return null;
  }
}

export function AddFolder({ onAdded, variant = "plain" }: { onAdded: () => void; variant?: "plain" | "primary" }) {
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const add = async () => {
    setBusy(true);
    setMessage(null);
    try {
      const r = await pickFolder();
      setMessage(said(r));
      if (r.result === "added") onAdded();
    } catch {
      setMessage("HomePix couldn't open the folder window.");
    } finally {
      setBusy(false);
    }
  };
  return (
    <span className="hp-add">
      <Button variant={variant} onPress={add} isDisabled={busy}>
        Add folder
      </Button>
      {message && <span className="hp-muted">{message}</span>}
    </span>
  );
}
