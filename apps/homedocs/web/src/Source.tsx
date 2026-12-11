// SPDX-License-Identifier: AGPL-3.0-or-later
// A quote's source: its file name opens the document (the open-source design), a PDF at the quoted page, in a new
// tab. In the HomeDocs phone app (from 0.2) the app opens it instead, in the phone's own app for its kind (Android's
// web view can't show a PDF). A document on a drive that isn't connected says so, with no link.
import type { MouseEvent } from "react";
import type { Place } from "./api.ts";

type App = { open?: (id: string) => void };
const app = () => (window as unknown as { HomeDocsApp?: App }).HomeDocsApp;

export function sourceHref(place: Pick<Place, "file" | "file_id" | "page">): string {
  const pdf = place.file.toLowerCase().endsWith(".pdf");
  return `/api/file/${place.file_id}${pdf && place.page ? `#page=${place.page}` : ""}`;
}

export function Source({ place }: { place: Place }) {
  const where = place.where ? `, ${place.where}` : "";
  if (place.offline) return <p className="hd-source">{`${place.file}${where} (on a drive that isn't connected)`}</p>;
  const open = (e: MouseEvent) => {
    const a = app();
    if (typeof a?.open !== "function") return; // (a browser: the link itself)
    e.preventDefault();
    a.open(String(place.file_id));
  };
  return (
    <p className="hd-source">
      <a href={sourceHref(place)} target="_blank" rel="noopener" onClick={open}>
        {place.file}
      </a>
      {where && <span>{where}</span>}
    </p>
  );
}
