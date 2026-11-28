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
