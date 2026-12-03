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

/** Shares the item; null when shared or cancelled, else what went wrong, in words. */
export async function share(item: { id: number; path: string }): Promise<string | null> {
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
    await navigator.share({ files: [new File([blob], name, { type })] });
    return null;
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") return null;
    return "Couldn't share this photo.";
  }
}
