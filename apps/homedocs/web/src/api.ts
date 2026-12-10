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

export type Piece = {
  file: string;
  where: string;
  phrase: string;
  sentence: string;
  context: string;
  sure: boolean;
};

export type Closest = { file: string; where: string; passage: string };

export type Answer = {
  status: "answered" | "maybe" | "not_found" | "empty";
  pieces: Piece[];
  closest: Closest[];
};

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
export const ask = (question: string) => send<Answer>("POST", "/api/ask", { question });
export const addFolder = (path: string) => send<Settings>("POST", "/api/folders", { path });
export const removeFolder = (path: string) => send<Settings>("DELETE", "/api/folders", { path });
export const leaveOut = (path: string) => send<Settings>("POST", "/api/left-out", { path });
export const bringBack = (path: string) => send<Settings>("DELETE", "/api/left-out", { path });
export const setStartWithComputer = (on: boolean) => send<Settings>("PUT", "/api/start-with-computer", { on });
/** The tailnet address as a QR code (an SVG); 409 until Tailscale is ready. */
export const TAILNET_QR = "/api/qr";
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
