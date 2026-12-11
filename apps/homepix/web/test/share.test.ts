// SPDX-License-Identifier: AGPL-3.0-or-later
import { vi } from "vitest";
import { canShare, canShareMany, setShareSize, share, shareMany, shareSize } from "../src/viewer/share.ts";

type Bridge = { share: (id: string) => void; shareMany?: (ids: string, smaller: boolean) => void };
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

test("several in the HomePix app from 0.5: the app gets them all at once, at the size chosen", async () => {
  const bridge = { share: vi.fn(), shareMany: vi.fn() };
  win.HomePixApp = bridge;
  setShareSize("smaller");
  expect(canShareMany()).toBe(true);
  expect(await shareMany([3, 4])).toBeNull();
  expect(bridge.shareMany).toHaveBeenCalledWith("[3,4]", true);
});

test("an older app can't share several", () => {
  win.HomePixApp = { share: vi.fn() };
  expect(canShareMany()).toBe(false);
});

test("several in a phone's browser: each is fetched, then all go in one share", async () => {
  const shared = stubWebShare();
  setShareSize("smaller");
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      const video = url.startsWith("/media/4/");
      return new Response(new Blob(["x"]), {
        headers: {
          "Content-Type": video ? "video/mp4" : "image/jpeg",
          "Content-Disposition": `attachment; filename="${video ? "CLIP_4.mp4" : "IMG_3.HEIC"}"`,
        },
      });
    }),
  );
  expect(await shareMany([3, 4])).toBeNull();
  const files = shared.mock.calls[0]?.[0].files ?? [];
  expect(files.map((f) => f.name)).toEqual(["IMG_3.jpg", "CLIP_4.mp4"]);
  expect(vi.mocked(fetch).mock.calls[0]?.[0]).toBe("/media/3/download?size=2048");
});
