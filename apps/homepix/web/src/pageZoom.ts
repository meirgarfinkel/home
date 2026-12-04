// SPDX-License-Identifier: AGPL-3.0-or-later
// The page never zooms as a whole: a pinch is the grid's (its size) or the viewer's (the photo). iPhones zoom
// the page on their own "gesture" events even where the viewport says not to (Safari) or the touch is outside
// the grid (the top bar): those are stopped here. The grid and the viewer read touches, which still come.

export function stopPageZoom(doc: Document): void {
  const stop = (e: Event) => e.preventDefault();
  for (const type of ["gesturestart", "gesturechange"]) doc.addEventListener(type, stop, { passive: false });
}
