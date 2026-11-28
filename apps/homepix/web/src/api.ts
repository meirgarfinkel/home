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
