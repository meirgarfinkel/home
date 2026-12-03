// SPDX-License-Identifier: AGPL-3.0-or-later
import { vi } from "vitest";
import { canShare, share } from "../src/viewer/share.ts";

type Bridge = { share: (id: string) => void };
const win = window as unknown as { HomePixApp?: Bridge };
const item = { id: 7, path: "2026/IMG_7.jpg" };

afterEach(() => {
  delete win.HomePixApp;
  vi.unstubAllGlobals();
});

function stubWebShare(can = true) {
  const shared = vi.fn(async (_data: ShareData) => {});
  vi.stubGlobal("navigator", { ...navigator, canShare: () => can, share: shared });
  return shared;
}

test("in the HomePix app, the app shares it (nothing is fetched by the page)", async () => {
  const bridge = { share: vi.fn() };
  win.HomePixApp = bridge;
  const fetched = vi.fn();
  vi.stubGlobal("fetch", fetched);
  expect(canShare()).toBe(true);
  expect(await share(item)).toBeNull();
  expect(bridge.share).toHaveBeenCalledWith("7");
  expect(fetched).not.toHaveBeenCalled();
});

test("in a phone's browser, the original is fetched and shared as a file named as the photo", async () => {
  const shared = stubWebShare();
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(new Blob(["jpg"]), { headers: { "Content-Type": "image/jpeg" } })),
  );
  expect(canShare()).toBe(true);
  expect(await share(item)).toBeNull();
  const files = shared.mock.calls[0]?.[0].files ?? [];
  expect(files[0]?.name).toBe("IMG_7.jpg");
  expect(files[0]?.type).toBe("image/jpeg");
  expect(vi.mocked(fetch).mock.calls[0]?.[0]).toBe("/media/7/download");
});

test("cancelling the share menu says nothing", async () => {
  const shared = stubWebShare();
  shared.mockRejectedValueOnce(new DOMException("cancelled", "AbortError"));
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(new Blob(["x"], { type: "image/jpeg" }))),
  );
  expect(await share(item)).toBeNull();
});

test("a failure is said in words", async () => {
  stubWebShare();
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response("no", { status: 500 })),
  );
  expect(await share(item)).toBe("Couldn't share this photo.");
});

test("where files can't be shared, there's no Share", () => {
  stubWebShare(false);
  expect(canShare()).toBe(false);
  vi.stubGlobal("navigator", { ...navigator, canShare: undefined, share: undefined });
  expect(canShare()).toBe(false);
});
