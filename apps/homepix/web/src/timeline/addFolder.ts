// SPDX-License-Identifier: AGPL-3.0-or-later
// Add folder: opens the computer's own folder window (the owner's choice). A folder that's added shows in the
// menu's status ("Looking through …"); one that can't be added is explained in words.
import type { PickResult } from "../api.ts";

export function addFolderMessage(r: PickResult): string | null {
  switch (r.result) {
    case "already":
      return `That folder is already in HomePix (${r.label}).`;
    case "overlaps":
      return `That folder overlaps ${r.label}, which is already in HomePix.`;
    case "hidden":
      return "HomePix doesn't add hidden folders (names starting with a dot).";
    case "unavailable":
    case "not-a-folder":
      return r.message;
    default:
      return null;
  }
}
