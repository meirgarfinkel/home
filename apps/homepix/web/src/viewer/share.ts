// SPDX-License-Identifier: AGPL-3.0-or-later
// Share (the phone app design, 2026-12-03): the phone's own share menu with the original photo or video. In the
// HomePix app, the app does it (window.HomePixApp, put there before the page loads: it fetches the original
// through its own Tailscale and opens Android's or iPhone's share menu). In a phone's browser, the Web Share API
// with the file. Elsewhere there's no Share.

type Bridge = {
  share: (id: string) => void;
  shareSized?: (id: string, smaller: boolean) => void;
  shareMany?: (idsJson: string, smaller: boolean) => void; // (the app from 0.5)
};
const bridge = () => (window as unknown as { HomePixApp?: Bridge }).HomePixApp;

/** Share photos as (Settings → Sharing from this phone): the original, or smaller and quicker to send (2,048 px
 * JPEG, its date and place kept). Each phone chooses; kept in the page's storage on it. */
export type ShareSize = "original" | "smaller";
const SIZE_KEY = "homepix.shareSize";
export const shareSize = (): ShareSize => (localStorage.getItem(SIZE_KEY) === "smaller" ? "smaller" : "original");
export const setShareSize = (size: ShareSize) => localStorage.setItem(SIZE_KEY, size);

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

export async function share(item: { id: number; path: string; kind?: string }): Promise<Shared> {
  const smaller = shareSize() === "smaller" && item.kind !== "video"; // (a video is always sent as it is)
  const app = bridge();
  if (app && typeof app.share === "function") {
    if (typeof app.shareSized === "function") app.shareSized(String(item.id), smaller);
    else app.share(String(item.id)); // (an older app: the original)
    return null;
  }
  try {
    const response = await fetch(`/media/${item.id}/download${smaller ? "?size=2048" : ""}`);
    if (!response.ok) throw new Error(String(response.status));
    const blob = await response.blob();
    const whole = item.path.split("/").pop() || "photo";
    const name = smaller ? `${whole.replace(/\.[^.]*$/, "")}.jpg` : whole;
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

/** Can several be shared at once here: in a phone's browser, or the HomePix app from 0.5 (an older app can't). */
export function canShareMany(): boolean {
  const app = bridge();
  if (app && typeof app.share === "function") return typeof app.shareMany === "function";
  return canShare();
}

/** Several photos in one share menu, each at the size Settings says (videos as they are). */
export async function shareMany(ids: number[]): Promise<Shared> {
  const smaller = shareSize() === "smaller";
  const app = bridge();
  if (app && typeof app.shareMany === "function") {
    app.shareMany(JSON.stringify(ids), smaller);
    return null;
  }
  try {
    const files = await Promise.all(
      ids.map(async (id) => {
        const response = await fetch(`/media/${id}/download${smaller ? "?size=2048" : ""}`);
        if (!response.ok) throw new Error(String(response.status));
        const blob = await response.blob();
        const disposition = response.headers.get("content-disposition") ?? "";
        const whole = /filename="([^"]+)"/.exec(disposition)?.[1] ?? `photo-${id}`;
        const type = response.headers.get("content-type")?.split(";")[0] || blob.type;
        // the smaller copy is a JPEG; a video comes as it is
        const name = smaller && type === "image/jpeg" ? `${whole.replace(/\.[^.]*$/, "")}.jpg` : whole;
        return new File([blob], name, { type });
      }),
    );
    try {
      await navigator.share({ files });
      return null;
    } catch (e) {
      if (e instanceof DOMException && e.name === "NotAllowedError") return () => shareFiles(files);
      throw e;
    }
  } catch (e) {
    return failed(e);
  }
}

async function shareFiles(files: File[]): Promise<string | null> {
  try {
    await navigator.share({ files });
    return null;
  } catch (e) {
    return failed(e);
  }
}
