// SPDX-License-Identifier: AGPL-3.0-or-later
// homedocs' API, as the pages use it.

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

async function get<T>(path: string): Promise<T> {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`${path}: ${response.status}`);
  return (await response.json()) as T;
}

async function send<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await fetch(path, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new Error(typeof data?.detail === "string" ? data.detail : `${path}: ${response.status}`);
  return data as T;
}

export const getStatus = () => get<Status>("/api/status");
export const getSettings = () => get<Settings>("/api/settings");
export const getLibrary = () => get<Library>("/api/library");
export const ask = (question: string) => send<Answer>("POST", "/api/ask", { question });
export const addFolder = (path: string) => send<Settings>("POST", "/api/folders", { path });
export const removeFolder = (path: string) => send<Settings>("DELETE", "/api/folders", { path });
export const leaveOut = (path: string) => send<Settings>("POST", "/api/left-out", { path });
export const bringBack = (path: string) => send<Settings>("DELETE", "/api/left-out", { path });
export const firstRunDone = () => send<Settings>("POST", "/api/first-run/done");

/** One file, streamed as the raw body; onProgress gets 0 to 1 as it goes up. */
export function uploadFile(file: File, onProgress: (fraction: number) => void): Promise<UploadResult> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `/api/documents?name=${encodeURIComponent(file.name)}`);
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(e.loaded / e.total);
    xhr.onload = () => (xhr.status < 300 ? resolve(JSON.parse(xhr.responseText)) : reject(new Error(xhr.responseText)));
    xhr.onerror = () => reject(new Error("The upload didn't reach homedocs."));
    xhr.send(file);
  });
}
