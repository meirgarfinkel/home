// SPDX-License-Identifier: AGPL-3.0-or-later
// homeview's API, as the pages use it.
import { getJson, sendJson } from "@home/design";

export type Camera = {
  id: string;
  name: string;
  kind: "kasa" | "onvif" | "rtsp";
  host: string;
  ptz: boolean;
  local_only: boolean;
};

export type Settings = { cameras: Camera[]; start_with_computer: boolean; reader_problem: string | null };
export type Status = { first_run_done: boolean; tailnet_url: string | null };
export type Me =
  | { kind: "owner" }
  | { kind: "tailnet"; login: string | null; name: string | null; device: string | null };
export type PhoneState = {
  state: "off" | "starting" | "needs-login" | "ready" | "error";
  signInUrl: string | null;
  address: string | null;
  message: string | null;
};
export type Direction = "up" | "down" | "left" | "right";
export type Found = { host: string; name: string; model?: string; port?: number };
export type Saved = { camera: Camera };

export type OnboardingPhase =
  | "reset-camera"
  | "join-camera-wifi"
  | "scanning"
  | "choose-wifi"
  | "sending"
  | "return-home"
  | "waiting-for-camera"
  | "finishing"
  | "done"
  | "failed";

export type Onboarding = {
  phase: OnboardingPhase;
  auto_wifi: boolean;
  camera_wifi?: string;
  camera?: { model: string; host: string };
  networks?: { ssid: string; signal: number | null; open: boolean; band: string }[];
  result?: { name: string; host: string; linked: boolean; warnings: string[] };
  error?: { message: string; retry_from: string };
};

export const getStatus = () => getJson<Status>("/api/status");
export const getMe = () => getJson<Me>("/api/me");
export const getSettings = () => getJson<Settings>("/api/settings");
export const getPhone = () => getJson<PhoneState>("/api/phone");
export const removeCamera = (id: string) => sendJson<Settings>("DELETE", `/api/cameras/${encodeURIComponent(id)}`);
export const setStartWithComputer = (on: boolean) => sendJson<Settings>("PUT", "/api/start-with-computer", { on });

export const move = (id: string, direction: Direction) =>
  sendJson<unknown>("POST", `/api/cameras/${encodeURIComponent(id)}/move`, { direction });
export const stop = (id: string) => sendJson<unknown>("POST", `/api/cameras/${encodeURIComponent(id)}/stop`);

export const scanKasa = () => sendJson<{ cameras: Found[] }>("POST", "/api/setup/kasa/scan");
export const addKasa = (username: string, password: string, host = "") =>
  sendJson<Saved>("POST", "/api/setup/kasa/add", { username, password, host });
export const startNewKasa = (mode: "account" | "local", username = "", password = "") =>
  sendJson<Onboarding>("POST", "/api/setup/kasa/new", { mode, username, password });
export const getNewKasa = () => getJson<Onboarding>("/api/setup/kasa/new");
export const answerNewKasa = (answer: Record<string, string>) =>
  sendJson<Onboarding>("POST", "/api/setup/kasa/new/answer", answer);
export const cancelNewKasa = () => sendJson<Onboarding>("DELETE", "/api/setup/kasa/new");
export const scanOther = () => sendJson<{ cameras: Found[] }>("POST", "/api/setup/other/scan");
export const addOther = (body: {
  host?: string;
  port?: number;
  rtsp_url?: string;
  username: string;
  password: string;
  name?: string;
}) => sendJson<Saved>("POST", "/api/setup/other/add", body);
