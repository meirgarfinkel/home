// SPDX-License-Identifier: AGPL-3.0-or-later
// homedocs' API, as the pages use it.
import { getJson, sendJson, uploadFile } from "@home/design";

export type Settings = {
  folders: string[];
  left_out: string[];
  start_with_computer: boolean;
  first_run_done: boolean;
  added_folder: string;
};

export type Status = { first_run_done: boolean; tailnet_url: string | null };

/** Where a quote is: its document (its number in the index, to open it) and the place in it. */
export type Place = { file: string; file_id: number; page: number | null; offline: boolean; where: string };

export type Piece = Place & {
  passage_id: number;
  phrase: string;
  sentence: string;
  context: string;
  sure: boolean;
};

export type Closest = Place & { passage: string };

/** "Tell me about": what the documents say about a subject, by document. */
export type About = { subject: string; files: (Place & { lines: Piece[] })[] };

export type Answer = {
  status: "answered" | "maybe" | "not_found" | "empty" | "about";
  pieces: Piece[];
  closest: Closest[];
  about: About | null;
  passage_ids: number[];
};

/** An earlier question in the conversation and the passages its quotes came from. */
export type Turn = { question: string; passage_ids: number[] };

export type Sentence = { start: number; end: number; checked: boolean; backed: boolean; passage_id: number | null };

/** The rest of an answer, after its quotes, as it comes (/api/more). */
export type MoreEvent =
  | { type: "part"; part: string; pieces: Piece[] }
  | { type: "about"; list: About }
  | { type: "text"; text: string }
  | { type: "done"; text: string | null; sentences: Sentence[]; seconds?: number; first_word?: number | null }
  | { type: "nothing"; subject: string }
  | { type: "off"; why: string };

export type MoreBody = { question: string; history: Turn[]; quoted: number[] };

export type Library = {
  files: Record<"indexed" | "pending" | "failed" | "skipped" | "offline", number>;
  unreadable: { path: string; name: string; why: string }[];
  passages: number;
};

export type UploadResult = {
  name: string;
  status: "saved" | "already_here" | "too_large" | "unsupported";
  why: string | null;
};

const get = getJson;
const send = sendJson;

export type Me =
  | { kind: "owner" }
  | { kind: "tailnet"; login: string | null; name: string | null; device: string | null };

export type PhoneState = {
  state: "off" | "starting" | "needs-login" | "ready" | "error";
  signInUrl: string | null;
  address: string | null;
  message: string | null;
};

export type PickResult = Settings &
  ({ result: "added" | "left-out" | "cancelled" } | { result: "unavailable"; message: string });

export const getMe = () => get<Me>("/api/me");
export const getPhone = () => get<PhoneState>("/api/phone");
/** Opens the computer's own folder window; the chosen folder is added. */
export const pickFolder = () => send<PickResult>("POST", "/api/folders/pick");
/** Opens the computer's own folder window to choose a folder to leave out (inside a searched one). */
export const pickLeftOut = () => send<PickResult>("POST", "/api/left-out/pick");
export const getStatus = () => get<Status>("/api/status");
export const getSettings = () => get<Settings>("/api/settings");
export const getLibrary = () => get<Library>("/api/library");
export const ask = (question: string, history: Turn[] = []) => send<Answer>("POST", "/api/ask", { question, history });

/** The rest of the answer, each event to onEvent as it comes; ends when the server's done or signal aborts. */
export async function more(body: MoreBody, onEvent: (e: MoreEvent) => void, signal: AbortSignal): Promise<void> {
  const response = await fetch("/api/more", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
  if (!response.ok || !response.body) throw new Error(`/api/more: ${response.status}`);
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) return;
    buffer += value;
    let end = buffer.indexOf("\n\n");
    while (end >= 0) {
      const block = buffer.slice(0, end);
      buffer = buffer.slice(end + 2);
      if (block.startsWith("data: ") && !signal.aborted) onEvent(JSON.parse(block.slice(6)) as MoreEvent);
      end = buffer.indexOf("\n\n");
    }
  }
}
export const addFolder = (path: string) => send<Settings>("POST", "/api/folders", { path });
export const removeFolder = (path: string) => send<Settings>("DELETE", "/api/folders", { path });
export const leaveOut = (path: string) => send<Settings>("POST", "/api/left-out", { path });
export const bringBack = (path: string) => send<Settings>("DELETE", "/api/left-out", { path });
export const setStartWithComputer = (on: boolean) => send<Settings>("PUT", "/api/start-with-computer", { on });
export type ModelsState = {
  state: "idle" | "downloading" | "done" | "error";
  done: number;
  total: number;
  file: string | null;
  error: string | null;
};
export const getModels = () => get<ModelsState>("/api/models");
export const startModels = () => send<ModelsState>("POST", "/api/models/download");
export const firstRunDone = () => send<Settings>("POST", "/api/first-run/done");

/** One file, streamed as the raw body; onProgress gets 0 to 1 as it goes up. */
export const uploadDocument = (file: File, onProgress: (fraction: number) => void) =>
  uploadFile<UploadResult>(`/api/documents?name=${encodeURIComponent(file.name)}`, file, onProgress);
