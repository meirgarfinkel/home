// SPDX-License-Identifier: AGPL-3.0-or-later
// TEMPORARY (2026-11-29): how long opening a photo takes on the owner's phone, step by step, sent to the
// computer's log (numbers only). Removed once the viewer is quick there.

let tapped = 0;
let how = "open";

/** A photo was asked for: opened from the timeline, or moved to. */
export function markOpen(kind: "open" | "move") {
  tapped = performance.now();
  how = kind;
}

function entry(url: string) {
  const abs = new URL(url, location.href).href;
  const list = performance.getEntriesByName(abs) as PerformanceResourceTiming[];
  return list.at(-1);
}

function steps(prefix: string, e: PerformanceResourceTiming | undefined, out: Record<string, number | string>) {
  if (!e || !tapped) return;
  out[`${prefix}Asked`] = Math.round(e.startTime - tapped);
  out[`${prefix}FirstByte`] = Math.round(e.responseStart - tapped);
  out[`${prefix}Done`] = Math.round(e.responseEnd - tapped);
  out[`${prefix}KB`] = Math.round(e.encodedBodySize / 1024);
  out[`${prefix}Proto`] = e.nextHopProtocol;
  for (const t of e.serverTiming ?? []) out[`${prefix}Server_${t.name}`] = Math.round(t.duration);
}

/** The photo is on screen, sharp: report the steps (once per open). */
export function reportShown(id: number, src: string) {
  if (!tapped) return;
  const out: Record<string, number | string> = {
    how,
    shown: Math.round(performance.now() - tapped),
    dpr: window.devicePixelRatio,
    w: window.innerWidth,
    h: window.innerHeight,
    kind: src.includes("/full/") ? "full" : "screen",
  };
  steps("info", entry(`/api/item/${id}`), out);
  steps("image", entry(src), out);
  tapped = 0;
  // the image's decode on the phone is what's left between imageDone and shown
  fetch("/api/timing", { method: "POST", body: JSON.stringify(out), keepalive: true }).catch(() => {});
}
