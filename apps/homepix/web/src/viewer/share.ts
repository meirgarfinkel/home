// SPDX-License-Identifier: AGPL-3.0-or-later
// Share (the phone app design, 2026-12-03): the phone's own share menu with the original photo or video. In the
// HomePix app, the app does it (window.HomePixApp, put there before the page loads: it fetches the original
// through its own Tailscale and opens Android's or iPhone's share menu). In a phone's browser, the Web Share API
// with the file. Elsewhere there's no Share.

type Bridge = { share: (id: string) => void };
const bridge = () => (window as unknown as { HomePixApp?: Bridge }).HomePixApp;

export function canShare(): boolean {
  if (typeof bridge()?.share === "function") return true;
  try {
    return !!navigator.canShare?.({ files: [new File([], "x.jpg", { type: "image/jpeg" })] });
  } catch {
    return false;
  }
}

/** What share gives back: null when shared or cancelled; what went wrong, in words; or, when the download took
 * longer than the browser lets a tap count (a big video), a second share to run on the next tap, with the file
 * already here. */
export type Shared = string | null | (() => Promise<string | null>);

export async function share(item: { id: number; path: string }): Promise<Shared> {
  const app = bridge();
  if (app && typeof app.share === "function") {
    app.share(String(item.id));
    return null;
  }
  try {
    const response = await fetch(`/media/${item.id}/download`);
    if (!response.ok) throw new Error(String(response.status));
    const blob = await response.blob();
    const name = item.path.split("/").pop() || "photo";
    const type = response.headers.get("content-type")?.split(";")[0] || blob.type;
    const file = new File([blob], name, { type });
    try {
      await navigator.share({ files: [file] });
      return null;
    } catch (e) {
      if (e instanceof DOMException && e.name === "NotAllowedError") return () => shareFile(file);
      throw e;
    }
  } catch (e) {
    return failed(e);
  }
}

async function shareFile(file: File): Promise<string | null> {
  try {
    await navigator.share({ files: [file] });
    return null;
  } catch (e) {
    return failed(e);
  }
}

function failed(e: unknown): string | null {
  return e instanceof DOMException && e.name === "AbortError" ? null : "Couldn't share this photo.";
}
