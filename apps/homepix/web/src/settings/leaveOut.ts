// SPDX-License-Identifier: AGPL-3.0-or-later
// Leave out a folder…: the computer's own folder window, inside one library folder; what can't be left out is
// explained in words.
import type { LeaveOutResult } from "../api.ts";

export function leaveOutMessage(r: LeaveOutResult, library: string): string | null {
  switch (r.result) {
    case "already":
      return "That folder is already left out.";
    case "outside":
      return `Choose a folder inside ${library}.`;
    case "unavailable":
    case "not-a-folder":
      return r.message;
    default:
      return null;
  }
}
