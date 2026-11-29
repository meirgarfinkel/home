// SPDX-License-Identifier: AGPL-3.0-or-later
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

async function get<T>(path: string): Promise<T> {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`${path}: ${response.status}`);
  return (await response.json()) as T;
}

export const getMe = () => get<Me>("/api/me");
export const getPhone = () => get<PhoneState>("/api/phone");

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
  | { result: "unavailable"; message: string };

export const getTimeline = () => get<TimelineData>("/api/timeline");
export const getMonth = (month: string) => get<MonthItems>(`/api/timeline/${month}`);

export async function pickFolder(): Promise<PickResult> {
  const response = await fetch("/api/libraries/pick", { method: "POST" });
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
};
export type LibraryFolder = { id: number; label: string; online: boolean; count: number };
export const getLibraries = () => get<LibraryFolder[]>("/api/libraries");
export const removeLibrary = (id: number) => post(`/api/libraries/${id}/remove`);

export const deleteItem = (id: number) => post(`/api/item/${id}/delete`);
export const lastChange = () => get<LastChange | null>("/api/changes/last");
export const undoChange = () => post("/api/changes/undo");
export const redoChange = () => post("/api/changes/redo");
