// SPDX-License-Identifier: AGPL-3.0-or-later
import { getJson, sendJson } from "@home/design";
// homepix's API, as the page uses it.

export type Me =
  | { kind: "owner" }
  | { kind: "tailnet"; login: string | null; name: string | null; device: string | null };

export type PhoneState = {
  state: "off" | "starting" | "needs-login" | "ready" | "error";
  signInUrl: string | null;
  address: string | null;
  message: string | null;
};

const get = getJson;

export const getMe = () => get<Me>("/api/me");
export const getPhone = () => get<PhoneState>("/api/phone");
export const getPaired = () => get<{ id: number; name: string } | null>("/api/phone/paired");

export type MonthCount = { month: string; count: number };
export type IndexStatus = {
  state: "idle" | "indexing" | "error";
  done: number;
  total: number;
  scanning: string | null;
  offline: { label: string; count: number }[];
  unreadable: number;
  message: string | null;
};
export type TimelineData = {
  months: MonthCount[];
  status: IndexStatus;
  thumbs: { format: string; sizes: number[] };
};
export type MonthItems = {
  ids: number[];
  kinds: string;
  durations: Record<string, number>;
  fingerprints: string[];
  shapes?: number[]; // width, height of each in turn (proportions only)
};
export type PickResult =
  | { result: "added" | "already" | "overlaps" | "hidden"; label: string }
  | { result: "cancelled" }
  | { result: "unavailable" | "not-a-folder"; message: string };

export const getTimeline = () => get<TimelineData>("/api/timeline");
export const getMonth = (month: string) => get<MonthItems>(`/api/timeline/${month}`);

/** A path, typed where the computer can't show its folder window, is checked by the server instead. */
const typedBody = (path?: string): RequestInit =>
  path === undefined
    ? { method: "POST" }
    : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ path }) };

export async function pickFolder(path?: string): Promise<PickResult> {
  const response = await fetch("/api/libraries/pick", typedBody(path));
  if (!response.ok) throw new Error(`pick: ${response.status}`);
  return (await response.json()) as PickResult;
}

export type ItemInfo = {
  id: number;
  kind: "photo" | "video" | "live";
  taken: string | null;
  dateSource: string;
  size: string;
  dimensions?: [number, number]; // the photo's pixels, read from the file
  shape?: [number, number]; // its proportions only (from the index), when the file can't be read
  camera?: string;
  lens?: string;
  exposure?: string;
  gps?: [number, number];
  duration?: number;
  library: string;
  path: string;
  offline: boolean;
  canRotate?: boolean; // Rotate is offered (a photo of a type that can be turned, without re-encoding it)
};

export const getItem = (id: number) => get<ItemInfo>(`/api/item/${id}`);

async function post(path: string): Promise<void> {
  const response = await fetch(path, { method: "POST" });
  if (!response.ok) {
    // the server's own words when it says why ("Couldn't delete IMG_1.jpg: …"), shown as they are
    const detail = await response
      .json()
      .then((b: { detail?: unknown }) => (typeof b?.detail === "string" ? b.detail : ""))
      .catch(() => "");
    throw new Error(detail || `${path}: ${response.status}`);
  }
}

export const openItem = (id: number) => post(`/api/item/${id}/open`);
export const showItem = (id: number) => post(`/api/item/${id}/show`);

/** The last change to files (Delete, …), and whether Undo or Redo can be offered now. */
export type LastChange = {
  summary: string;
  state: "waiting" | "running" | "done" | "interrupted" | "undone";
  canUndo: boolean;
  canRedo: boolean;
  undo?: string | null; // what Undo would take back (not always the last change)
  redo?: string | null; // what Redo would bring back
  problem?: string | null; // what went wrong in the last change (shown even when an earlier one can be undone)
};
export type LibraryFolder = {
  id: number;
  label: string;
  path: string | null; // where it is now; null when its drive is unplugged
  online: boolean;
  count: number; // the photos shown (left-out ones not counted)
  leftOut: { path: string; count: number }[]; // folders inside it left out, and how many photos each holds
};
export type LeaveOutResult =
  | { result: "left-out" | "already" | "outside"; label: string }
  | { result: "cancelled" }
  | { result: "unavailable" | "not-a-folder"; message: string };
export const getLibraries = () => get<LibraryFolder[]>("/api/libraries");
export const removeLibrary = (id: number) => post(`/api/libraries/${id}/remove`);
export async function leaveOut(id: number, path?: string): Promise<LeaveOutResult> {
  const response = await fetch(`/api/libraries/${id}/leave-out`, typedBody(path));
  if (!response.ok) throw new Error(`leave out: ${response.status}`);
  return (await response.json()) as LeaveOutResult;
}
export async function bringBack(id: number, path: string): Promise<void> {
  const response = await fetch(`/api/libraries/${id}/bring-back`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path }),
  });
  if (!response.ok) throw new Error(`bring back: ${response.status}`);
}

export const deleteItem = (id: number) => post(`/api/item/${id}/delete`);
/** A quarter turn clockwise; once done, its new fingerprint and shape (its pictures are new). */
export type Rotated = { done: boolean; fingerprint?: string | null; shape?: [number, number] | null };
/** Selected photos, each with the fingerprint it showed (one whose id now names another photo is left alone). */
export type Selected = { ids: number[]; fingerprints: string[] };
export const deleteItems = (p: Selected) =>
  send<{ ok: boolean; done: boolean; unplugged: number }>("/api/items/delete", "POST", p);
export const rotateItem = (id: number) => send<Rotated>(`/api/item/${id}/rotate`, "POST");
export const lastChange = () => get<LastChange | null>("/api/changes/last");
export const undoChange = () => post("/api/changes/undo");
export const redoChange = () => post("/api/changes/redo");

// --- imports (Settings) ---------------------------------------------------------------------------------

export type ImportInfo = {
  id: number;
  name: string;
  comesFrom: string | null; // its path today; null when its drive is unplugged
  comesFromLabel: string;
  goesInto: string; // "Pictures/iCloud"
  goesIntoPath: string | null;
  tidy: boolean;
  emptyAfter: boolean;
  askFirst: boolean;
  paused: boolean;
  checked: string | null; // "2026-12-03 10:42:00", the computer's local time
  imported: string | null;
  importedCount: number | null;
  waiting: string | null; // why it can't run now
  pending: number; // found, waiting for Review (ask first)
  phone: boolean; // a phone's own import: its photos are sent from the phone
};
export type ImportSettings = {
  name: string;
  comesFrom: string | null; // null: unchanged (or newFolder)
  newFolder?: boolean; // Comes from: a new folder named after it, made on saving
  goesInto: string | null; // null: unchanged (or intoLibrary)
  intoLibrary?: number | null; // Goes into: <library>/<name>, or with tidy the library's year folders
  tidy: boolean;
  emptyAfter: boolean;
  askFirst: boolean;
  confirmLeaveOut: boolean;
};
export type SaveResult = { ok: true; id: number } | { problem: string } | { confirm: string };
export type ChooseResult =
  | { result: "chosen"; path: string }
  | { result: "cancelled" }
  | { result: "unavailable" | "not-a-folder"; message: string };
export type ReviewFile = { path: string; goesTo: string; kind: "photo" | "video" };

const send = <T>(path: string, method: string, body?: unknown) => sendJson<T>(method, path, body);

export const getImports = () => get<ImportInfo[]>("/api/imports");
export type Suggestions = {
  found: { label: string; path: string }[]; // photo-sync folders on this computer (iCloud, Dropbox, OneDrive)
  newFolderIn: string; // where a new folder named after the import is made
  libraries: { id: number; label: string; path: string | null }[];
};
export const getSuggestions = () => get<Suggestions>("/api/imports/suggest");
export const chooseFrom = (path?: string) =>
  send<ChooseResult>("/api/imports/pick-from", "POST", path === undefined ? undefined : { path });
export const chooseInto = (path?: string) =>
  send<ChooseResult>("/api/imports/pick-into", "POST", path === undefined ? undefined : { path });
export const saveImport = (id: number | null, s: ImportSettings) =>
  id === null ? send<SaveResult>("/api/imports", "POST", s) : send<SaveResult>(`/api/imports/${id}`, "PUT", s);
export const pauseImport = (id: number, paused: boolean) => send(`/api/imports/${id}/pause`, "POST", { paused });
export const checkImport = (id: number) => send(`/api/imports/${id}/check`, "POST");
export const removeImport = (id: number) => send(`/api/imports/${id}`, "DELETE");
export const getReview = (id: number) => get<{ files: ReviewFile[] }>(`/api/imports/${id}/review`);
export const reviewThumb = (id: number, path: string) =>
  `/api/imports/${id}/review/thumb?path=${encodeURIComponent(path)}`;
export const importReviewed = (id: number, unticked: string[]) =>
  send(`/api/imports/${id}/review`, "POST", { unticked });
export const cancelReview = (id: number) => send(`/api/imports/${id}/review/cancel`, "POST");

// --- search (the search design) ------------------------------------------------------------------------------

/** A group of photos found: "matches", "related", "guessed", "undated" or a month "YYYY-MM", in the
 * timeline's shape, so the page shows and walks it as it does a month. */
export type SearchGroup = MonthItems & { key: string; title: string | null };
export type SearchResult = {
  parts: string[]; // how the search was read: names, the date, the description in quotes
  which: { word: string; names: string[] }[]; // a first name more than one person has
  groups: SearchGroup[];
  total: number;
  reading: { done: number; total: number }; // photos read for search so far
  problem: string | null;
  nothing: string | null;
};
export const search = (q: string) => get<SearchResult>(`/api/search?q=${encodeURIComponent(q)}`);

// --- people (the people design) ------------------------------------------------------------------------------

/** A face: its box in its photo (fractions), who it is, and an item to open its photo by. */
export type Face = {
  id: number;
  item: number;
  x: number;
  y: number;
  w: number;
  h: number;
  person: number | null;
  name: string | null;
};
export type Person = { id: number; name: string; photos: number; face: Face | null };
/** who: how many groups of faces to ask about (null: none at all). */
export type PeopleList = { who: number | null; people: Person[] };
/** A group of look-alikes to ask about: someone new, or it might be (or looks like) someone named. */
export type WhoGroup = { tier: "new" | "maybe" | "known"; like: string | null; faces: Face[] };
export type PersonPhotos = { name: string; groups: SearchGroup[]; total: number };
type Done = { ok: boolean; done: boolean };

export const facePicture = (id: number) => `/api/faces/${id}/picture`;
export const getPeople = () => get<PeopleList>("/api/people");
export const getWho = () => get<{ groups: WhoGroup[]; names: string[] }>("/api/people/who");
export const getFollowUp = (name: string) =>
  get<{ faces: Face[] }>(`/api/people/follow-up?name=${encodeURIComponent(name)}`);
/** Someone's faces, least like them first; best: that many, most like them first. */
export const getPersonFaces = (id: number, best = 0) =>
  get<{ name: string; count: number; faces: Face[] }>(`/api/people/${id}/faces${best ? `?best=${best}` : ""}`);
export const getItemFaces = (id: number) => get<{ faces: Face[] }>(`/api/item/${id}/faces`);
export const getPersonPhotos = (id: number) => get<PersonPhotos>(`/api/people/${id}/photos`);
export const likeTicked = (faces: number[], to: number[]) =>
  send<{ faces: number[] }>("/api/people/like", "POST", { faces, to });
export const nameFaces = (faces: number[], name: string) => send<Done>("/api/people/name", "POST", { faces, name });
export const notThem = (faces: number[], person: number | null) =>
  send<Done>("/api/people/not", "POST", { faces, person });
export const confirmFaces = (yes: number[], no: number[], name: string) =>
  send<Done>("/api/people/confirm", "POST", { yes, no, name });
export const hideFaces = (faces: number[]) => send<Done>("/api/people/hide", "POST", { faces });
export const renamePerson = (id: number, name: string) =>
  send<Done & { person: number }>(`/api/people/${id}/rename`, "POST", { name });
export const mergePerson = (id: number, into: number) => send<Done>(`/api/people/${id}/merge`, "POST", { into });
export const forgetPerson = (id: number) => send<Done>(`/api/people/${id}/forget`, "POST");

// --- duplicates ------------------------------------------------------------------------------------------

export type DupCopy = {
  id: number;
  fingerprint: string;
  kind: string;
  width: number | null;
  height: number | null;
  size: number;
  path: string; // where it is (with its library's name, when there are several)
  taken: string | null;
};
export type DupGroup = { key: string; how: "exact" | "near"; skipped: boolean; keep: number; copies: DupCopy[] };
export type Duplicates = {
  groups: DupGroup[];
  count: { groups: number; extras: number; skipped: number };
  unchecked: number; // photos not yet looked at
};
/** What Move all would do: files to the Trash, details a kept copy takes, renames; token: this very plan. */
export type DupPreview = {
  groups: number;
  files: number;
  details: { keeper: string; text: string }[];
  renamed: { from: string; to: string }[];
  exiftool: boolean;
  token: string;
};
/** Move all found the duplicates changed since the preview: nothing was done; here's the new preview. */
export class StaleDuplicates extends Error {
  constructor(
    message: string,
    readonly preview: DupPreview,
  ) {
    super(message);
  }
}

export const getDuplicates = () => get<Duplicates>("/api/duplicates");
/** Declutter: photos that may be junk, by kind, most likely first. */
export type Clutter = { key: string; title: string; ids: number[]; fingerprints: string[] };
export type Declutter = { sections: Clutter[]; total: number; unread: number; problem: string | null };
export const getDeclutter = () => get<Declutter>("/api/declutter");
export const getClutterPhotos = (key: string) =>
  get<{ groups: SearchGroup[]; total: number }>(`/api/declutter/${encodeURIComponent(key)}/photos`);
/** Picked photos, each with the fingerprint it showed (one whose id now names another photo is left alone). */
export type Picked = { ids: number[]; fingerprints: string[] };
export const keepClutter = (p: Picked) => send<Done>("/api/declutter/keep", "POST", p);
export const trashClutter = (p: Picked) => send<Done & { unplugged: number }>("/api/declutter/trash", "POST", p);
export const getDuplicatePhotos = (key: string) =>
  get<{ groups: SearchGroup[]; total: number }>(`/api/duplicates/${encodeURIComponent(key)}/photos`);
export const keepCopy = (key: string, item: number) => send("/api/duplicates/keep", "POST", { key, item });
export const skipGroup = (key: string, skipped: boolean) => send("/api/duplicates/skip", "POST", { key, skipped });
export const notDuplicates = (keys: string[]) => send<Done>("/api/duplicates/apart", "POST", { keys });
export const previewDuplicates = () => send<DupPreview>("/api/duplicates/preview", "POST");
/** What Move all left as it was, and why (a kept copy ExifTool couldn't write). */
export type Moved = Done & { skipped?: { path: string; why: string }[] };
export async function trashDuplicates(token: string): Promise<Moved> {
  const response = await fetch("/api/duplicates/trash", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token }),
  });
  if (response.status === 409) {
    const { detail } = (await response.json()) as { detail: { message: string; preview: DupPreview } };
    throw new StaleDuplicates(detail.message, detail.preview);
  }
  if (!response.ok) throw new Error(`move all: ${response.status}`);
  return (await response.json()) as Moved;
}

/** What Organize library would do (PIX-3.2): counts, and a few of its changes, library-relative. */
export type OrganizePreview = {
  files: number;
  renamed: number;
  moved: number;
  unsorted: number;
  examples: { from: string; to: string }[];
  reading?: number; // photos HomePix is still adding (not in the preview: left for next time)
};
export const previewOrganize = () => send<OrganizePreview>("/api/organize/preview", "POST");
export const organizeLibrary = () => send<Done>("/api/organize", "POST");

/** Auto start (the computer's own): HomePix starts, in the tray, when the person logs in. */
export const getAutoStart = () => get<{ on: boolean }>("/api/start-with-computer");
export const setAutoStart = (on: boolean) => send<{ on: boolean }>("/api/start-with-computer", "PUT", { on });
