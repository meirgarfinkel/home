// SPDX-License-Identifier: AGPL-3.0-or-later
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { App } from "../src/App.tsx";
import * as api from "../src/api.ts";
import { directionOf, Holder, REPEAT_MS } from "../src/hold.ts";
import { watch } from "../src/live.ts";
import { Setup } from "../src/Setup.tsx";

afterEach(() => {
  vi.restoreAllMocks();
  vi.useRealTimers();
  window.history.replaceState(null, "", "/");
});

const nursery: api.Camera = {
  id: "cam-1",
  name: "Nursery",
  kind: "kasa",
  host: "192.168.1.20",
  ptz: true,
  local_only: false,
};

function settings(cameras: api.Camera[]): api.Settings {
  return { cameras, start_with_computer: false, reader_problem: null };
}

test("the joystick's direction is the stronger push, none near the middle", () => {
  expect(directionOf(5, 3, 56)).toBeNull();
  expect(directionOf(40, 10, 56)).toBe("right");
  expect(directionOf(-40, 10, 56)).toBe("left");
  expect(directionOf(10, -40, 56)).toBe("up");
  expect(directionOf(10, 40, 56)).toBe("down");
});

test("held, the move is sent again until let go, then stop", async () => {
  vi.useFakeTimers();
  const sent: string[] = [];
  const h = new Holder({
    move: async (d) => sent.push(d),
    stop: async () => sent.push("stop"),
  });
  h.push("left");
  h.push("left"); // (the same push again sends nothing more)
  vi.advanceTimersByTime(REPEAT_MS * 2 + 10);
  h.release();
  vi.advanceTimersByTime(REPEAT_MS * 2);
  await Promise.resolve();
  expect(sent).toEqual(["left", "left", "left", "stop"]);
});

test("a move the camera refuses lets go and says why", async () => {
  const said: string[] = [];
  const stops: number[] = [];
  const h = new Holder({
    move: async () => {
      throw new Error("The camera didn't move.");
    },
    stop: async () => stops.push(1),
    onProblem: (m) => said.push(m),
  });
  h.push("up");
  await waitFor(() => expect(said).toEqual(["The camera didn't move."]));
  expect(h.holding).toBeNull();
});

class FakeSocket {
  static last: FakeSocket;
  sent: string[] = [];
  binaryType = "";
  onopen: (() => void) | null = null;
  onmessage: ((e: { data: unknown }) => void) | null = null;
  onclose: (() => void) | null = null;
  constructor(readonly url: string) {
    FakeSocket.last = this;
  }
  send(s: string) {
    this.sent.push(s);
  }
  close() {
    this.onclose?.();
  }
}

function withMediaSource() {
  class FakeMediaSource extends EventTarget {
    static isTypeSupported = (t: string) => t.includes("avc1") || t.includes("flac");
    readyState = "closed";
  }
  vi.stubGlobal("MediaSource", FakeMediaSource);
  vi.stubGlobal("URL", { ...URL, createObjectURL: () => "blob:x", revokeObjectURL: () => undefined });
}

test("watching asks for the codecs this browser plays, and says when the camera is away", () => {
  vi.useFakeTimers();
  withMediaSource();
  const states: string[] = [];
  const video = document.createElement("video");
  const stop = watch({
    video,
    cameraId: "cam-1",
    url: "ws://x/live",
    socket: (u) => new FakeSocket(u) as unknown as WebSocket,
    onState: (s) => states.push(s),
  });
  const first = FakeSocket.last;
  first.onopen?.();
  expect(JSON.parse(first.sent[0] ?? "")).toEqual({ type: "mse", value: "avc1.640029,avc1.64002A,avc1.640033,flac" });
  first.onmessage?.({ data: JSON.stringify({ type: "error" }) });
  expect(states).toContain("away");
  vi.advanceTimersByTime(3100);
  expect(FakeSocket.last).not.toBe(first); // (tried again by itself)
  stop();
  vi.unstubAllGlobals();
});

test("a browser without live video says so", () => {
  vi.stubGlobal("MediaSource", undefined);
  const states: string[] = [];
  watch({ video: document.createElement("video"), cameraId: "c", onState: (s) => states.push(s) });
  expect(states).toEqual(["unplayable"]);
  vi.unstubAllGlobals();
});

test("the owner with no camera starts at setup", async () => {
  vi.spyOn(api, "getSettings").mockResolvedValue(settings([]));
  vi.spyOn(api, "getMe").mockResolvedValue({ kind: "owner" });
  render(<App />);
  expect(await screen.findByRole("heading", { name: "Set up your camera" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /without an account/ })).toBeInTheDocument();
});

test("a phone with no camera yet is told where to set one up", async () => {
  vi.spyOn(api, "getSettings").mockResolvedValue(settings([]));
  vi.spyOn(api, "getMe").mockResolvedValue({ kind: "tailnet", login: null, name: null, device: null });
  render(<App />);
  expect(await screen.findByText(/Set one up on the computer HomeView runs on/)).toBeInTheDocument();
});

test("the viewer shows the camera with sound off, Full, and a joystick for a camera that moves", async () => {
  withMediaSource();
  vi.stubGlobal("WebSocket", FakeSocket);
  vi.spyOn(api, "getSettings").mockResolvedValue(settings([nursery]));
  vi.spyOn(api, "getMe").mockResolvedValue({ kind: "tailnet", login: null, name: null, device: null });
  render(<App />);
  expect(await screen.findByRole("heading", { name: "Nursery" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Sound" })).toHaveAttribute("aria-pressed", "false");
  expect(screen.getByRole("button", { name: "Full screen" })).toBeInTheDocument();
  expect(screen.getByRole("group", { name: /Move the camera/ })).toBeInTheDocument();
  expect(screen.getByRole("status")).toHaveTextContent("Connecting to the camera…");
  vi.unstubAllGlobals();
});

test("the arrow keys move the camera and letting go stops it", async () => {
  withMediaSource();
  vi.stubGlobal("WebSocket", FakeSocket);
  const moves = vi.spyOn(api, "move").mockResolvedValue({});
  const stops = vi.spyOn(api, "stop").mockResolvedValue({});
  vi.spyOn(api, "getSettings").mockResolvedValue(settings([nursery]));
  vi.spyOn(api, "getMe").mockResolvedValue({ kind: "owner" });
  render(<App />);
  await screen.findByRole("heading", { name: "Nursery" });
  act(() => {
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowLeft" }));
  });
  act(() => {
    window.dispatchEvent(new KeyboardEvent("keyup", { key: "ArrowLeft" }));
  });
  expect(moves).toHaveBeenCalledWith("cam-1", "left");
  expect(stops).toHaveBeenCalledWith("cam-1");
  vi.unstubAllGlobals();
});

test("a camera that doesn't move has no joystick", async () => {
  withMediaSource();
  vi.stubGlobal("WebSocket", FakeSocket);
  vi.spyOn(api, "getSettings").mockResolvedValue(settings([{ ...nursery, ptz: false }]));
  vi.spyOn(api, "getMe").mockResolvedValue({ kind: "owner" });
  render(<App />);
  await screen.findByRole("heading", { name: "Nursery" });
  expect(screen.queryByRole("group", { name: /Move the camera/ })).toBeNull();
  vi.unstubAllGlobals();
});

test("without an account, setup says plainly what that costs", async () => {
  render(<Setup first onDone={() => {}} />);
  await userEvent.click(screen.getByRole("button", { name: /without an account/ }));
  expect(screen.getByText(/anyone on your Wi-Fi who knows that login can watch it directly/)).toBeInTheDocument();
});

test("a working Kasa camera: the login's refusal is shown in words", async () => {
  vi.spyOn(api, "addKasa").mockRejectedValue(new Error("The camera didn't accept that email and password."));
  render(<Setup first onDone={() => {}} />);
  await userEvent.click(screen.getByRole("button", { name: /already works in the Kasa app/ }));
  await userEvent.type(screen.getByLabelText("Email"), "ann@example.com");
  await userEvent.type(screen.getByLabelText("Password"), "x");
  await userEvent.click(screen.getByRole("button", { name: "Find my camera" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("didn't accept that email and password");
});

test("a new camera: the steps follow the job, and the Wi-Fi is chosen from the camera's list", async () => {
  vi.spyOn(api, "startNewKasa").mockResolvedValue({ phase: "reset-camera", auto_wifi: false });
  const answer = vi.spyOn(api, "answerNewKasa").mockResolvedValue({
    phase: "choose-wifi",
    auto_wifi: false,
    networks: [{ ssid: "Lee Home", signal: -40, open: false, band: "2G" }],
  });
  render(<Setup first onDone={() => {}} />);
  await userEvent.click(screen.getByRole("button", { name: /without an account/ }));
  await userEvent.click(screen.getByRole("button", { name: "Continue" }));
  await userEvent.click(await screen.findByRole("button", { name: "The camera is reset" }));
  expect(answer).toHaveBeenCalledWith({ type: "camera-reset" });
  expect(await screen.findByRole("radio", { name: /Lee Home/ })).toBeChecked();
  await userEvent.type(screen.getByLabelText("Wi-Fi password"), "pw123456");
  await userEvent.click(screen.getByRole("button", { name: "Send it to the camera" }));
  expect(answer).toHaveBeenLastCalledWith({ type: "wifi", ssid: "Lee Home", passphrase: "pw123456", name: "" });
});

test("a fresh install opens into the setup, with the camera as its last step", async () => {
  vi.spyOn(api, "getSettings").mockResolvedValue(settings([]));
  vi.spyOn(api, "getMe").mockResolvedValue({ kind: "owner" });
  vi.spyOn(api, "getPhone").mockResolvedValue({
    state: "error",
    signInUrl: null,
    address: null,
    message: "No Tailscale.",
  });
  vi.spyOn(api, "setStartWithComputer").mockResolvedValue(settings([]));
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ finished: false }))));
  render(<App />);
  expect(await screen.findByText("Step 1 of 3")).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Continue" }));
  await userEvent.click(await screen.findByRole("button", { name: "Continue" }));
  expect(await screen.findByText("Step 3 of 3")).toBeVisible();
  expect(screen.getByRole("heading", { name: "Set up your camera" })).toBeInTheDocument();
  vi.unstubAllGlobals();
});

test("a phone never sees the setup", async () => {
  vi.spyOn(api, "getSettings").mockResolvedValue(settings([]));
  vi.spyOn(api, "getMe").mockResolvedValue({ kind: "tailnet", login: null, name: null, device: null });
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ finished: false }))));
  render(<App />);
  expect(await screen.findByText(/Set one up on the computer HomeView runs on/)).toBeInTheDocument();
  expect(screen.queryByText("Step 1 of 3")).toBeNull();
  vi.unstubAllGlobals();
});
