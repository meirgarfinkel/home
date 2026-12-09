// SPDX-License-Identifier: Apache-2.0
// A short buzz on a press, where the device allows it (Android browsers; iPhone's Safari doesn't vibrate pages).
export function buzz(ms = 8): void {
  if (typeof navigator !== "undefined" && typeof navigator.vibrate === "function") {
    navigator.vibrate(ms);
  }
}
