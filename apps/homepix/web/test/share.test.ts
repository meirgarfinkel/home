// SPDX-License-Identifier: AGPL-3.0-or-later
import { vi } from "vitest";
import { canShare, setShareSize, share, shareSize } from "../src/viewer/share.ts";

type Bridge = { share: (id: string) => void };
const win = window as unknown as { HomePixApp?: Bridge };
const item = { id: 7, path: "2026/IMG_7.jpg" };

afterEach(() => {
  delete win.HomePixApp;
  localStorage.clear();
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

test("when the download took too long for the browser, a second tap shares the file it already has", async () => {
  const shared = stubWebShare();
  shared.mockRejectedValueOnce(new DOMException("needs a tap", "NotAllowedError"));
  const fetched = vi.fn(async () => new Response(new Blob(["mp4"]), { headers: { "Content-Type": "video/mp4" } }));
  vi.stubGlobal("fetch", fetched);
  const result = await share({ id: 9, path: "2026/VID_9.mp4" });
  expect(typeof result).toBe("function");
  expect(await (result as () => Promise<string | null>)()).toBeNull();
  expect(fetched).toHaveBeenCalledTimes(1);
  expect(shared.mock.calls[1]?.[0].files?.[0]?.name).toBe("VID_9.mp4");
});

test("Share photos as: Original quality at first, then what this phone chose", () => {
  expect(shareSize()).toBe("original");
  setShareSize("smaller");
  expect(shareSize()).toBe("smaller");
});

test("smaller, in a phone's browser: the 2,048 px JPEG is fetched, named .jpg", async () => {
  setShareSize("smaller");
  const shared = stubWebShare();
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(new Blob(["jpg"]), { headers: { "Content-Type": "image/jpeg" } })),
  );
  expect(await share({ id: 7, path: "2026/IMG_7.HEIC", kind: "photo" })).toBeNull();
  expect(vi.mocked(fetch).mock.calls[0]?.[0]).toBe("/media/7/download?size=2048");
  expect(shared.mock.calls[0]?.[0].files?.[0]?.name).toBe("IMG_7.jpg");
});

test("smaller never changes a video: it's sent as it is", async () => {
  setShareSize("smaller");
  stubWebShare();
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(new Blob(["mp4"], { type: "video/mp4" }))),
  );
  await share({ id: 8, path: "2026/clip.mp4", kind: "video" });
  expect(vi.mocked(fetch).mock.calls[0]?.[0]).toBe("/media/8/download");
});

test("in the HomePix app, the choice goes to the app (an older app without it: the original)", async () => {
  setShareSize("smaller");
  const bridge = { share: vi.fn(), shareSized: vi.fn() };
  win.HomePixApp = bridge;
  await share({ id: 7, path: "a.jpg", kind: "photo" });
  expect(bridge.shareSized).toHaveBeenCalledWith("7", true);
  const older = { share: vi.fn() };
  win.HomePixApp = older;
  await share({ id: 7, path: "a.jpg", kind: "photo" });
  expect(older.share).toHaveBeenCalledWith("7");
});
