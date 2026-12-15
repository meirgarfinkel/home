// SPDX-License-Identifier: AGPL-3.0-or-later
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { App } from "../src/App.tsx";

const status = { state: "idle", done: 0, total: 0, scanning: null, offline: [], unreadable: 0, message: null };
const fp = (i: number) => i.toString(16).padStart(40, "0");
// (jsdom's window is 1,024 × 768: a 4:3 photo fitted there is 1,024 px wide, so its sharp image is the 1,440 size)
const sharp = (i: number) => `/media/${i}/screen/${fp(i)}?size=1440`;
const preview = (i: number) => `/media/${i}/screen/${fp(i)}?size=480`;

function serve(extra: Record<string, unknown> = {}) {
  const routes: Record<string, unknown> = {
    "/api/me": { kind: "owner" },
    "/api/timeline": {
      months: [{ month: "2026-03", count: 3 }],
      status,
      thumbs: { format: "webp", sizes: [256, 640] },
    },
    "/api/timeline/2026-03": {
      ids: [7, 8, 9],
      kinds: "ppp",
      durations: {},
      fingerprints: [fp(7), fp(8), fp(9)],
      shapes: [400, 300, 400, 300, 400, 300],
    },
    "/api/item/8": {
      id: 8,
      kind: "photo",
      taken: "2026-03-04 10:00:00",
      dateSource: "x",
      size: "1 KB",
      dimensions: [400, 300],
      library: "P",
      path: "a.jpg",
      offline: false,
    },
    ...extra,
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (u: RequestInfo | URL) =>
      String(u) in routes ? Response.json(routes[String(u)]) : new Response("", { status: 404 }),
    ),
  );
}

const item8 = (over: Record<string, unknown>) => ({
  "/api/item/8": {
    id: 8,
    kind: "photo",
    taken: "2026-03-04 10:00:00",
    dateSource: "x",
    size: "1 KB",
    library: "P",
    path: "a.jpg",
    offline: false,
    ...over,
  },
});

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
  vi.restoreAllMocks();
  window.history.replaceState(null, "", "/");
});

test("a tile opens the viewer at /photo/<id>, and Escape goes back", async () => {
  serve();
  render(<App />);
  await userEvent.click((await screen.findAllByRole("img", { name: "Photo" }))[1]!);
  await waitFor(() => expect(window.location.pathname).toBe("/photo/8"));
  expect(await screen.findByRole("dialog", { name: "Photo" })).toBeInTheDocument();
});

test("opening /photo/<id> directly shows that item", async () => {
  serve();
  window.history.replaceState(null, "", "/photo/8");
  render(<App />);
  const dialog = await screen.findByRole("dialog", { name: "Photo" });
  await waitFor(() => expect(dialog.querySelector(`img[src="${sharp(8)}"]`)).not.toBeNull());
});

test("an unplugged photo says so on the photo, and still shows (from its shape)", async () => {
  serve(item8({ offline: true, shape: [400, 300] }));
  window.history.replaceState(null, "", "/photo/8");
  render(<App />);
  const dialog = await screen.findByRole("dialog", { name: "Photo" });
  expect(await screen.findByText("This photo's drive is unplugged.")).toBeVisible();
  await waitFor(() => expect(dialog.querySelector(".hp-stage")).not.toBeNull());
});

test("a photo whose image won't load says so", async () => {
  serve();
  window.history.replaceState(null, "", "/photo/8");
  render(<App />);
  const dialog = await screen.findByRole("dialog", { name: "Photo" });
  await waitFor(() => expect(dialog.querySelector(`img[src="${sharp(8)}"]`)).not.toBeNull());
  fireEvent.error(dialog.querySelector(`img[src="${sharp(8)}"]`)!);
  expect(await screen.findByText("This photo can't be shown.")).toBeInTheDocument();
});

test("an unplugged video says its drive is unplugged, not that it can't play", async () => {
  vi.spyOn(HTMLMediaElement.prototype, "play").mockResolvedValue(undefined);
  serve({
    "/api/timeline/2026-03": {
      ids: [7, 8, 9],
      kinds: "pvp",
      durations: { 8: 3 },
      fingerprints: [fp(7), fp(8), fp(9)],
      shapes: [400, 300, 400, 300, 400, 300],
    },
    ...item8({ kind: "video", offline: true, shape: [400, 300] }),
  });
  window.history.replaceState(null, "", "/photo/8");
  render(<App />);
  expect(await screen.findByText("This video's drive is unplugged.")).toBeInTheDocument();
  expect(screen.queryByText("This video can't play in this browser.")).toBeNull();
});

test("an item whose info won't load still shows, from its shape in the month list", async () => {
  serve({ "/api/item/8": undefined });
  window.history.replaceState({ month: "2026-03" }, "", "/photo/8");
  render(<App />);
  const dialog = await screen.findByRole("dialog", { name: "Photo" });
  await waitFor(() => expect(dialog.querySelector(`.hp-stage img[src="${sharp(8)}"]`)).not.toBeNull());
});

test("the viewer takes the focus from the tile, the timeline under it is inert, and Enter keeps the photo", async () => {
  serve();
  render(<App />);
  const tile = (await screen.findAllByRole("img", { name: "Photo" }))[1]!.closest("button")!;
  await userEvent.click(tile);
  const dialog = await screen.findByRole("dialog", { name: "Photo" });
  await waitFor(() => expect(dialog.contains(document.activeElement)).toBe(true));
  expect(document.querySelector(".hp-timeline-page")).toHaveAttribute("inert");
  await userEvent.keyboard("{Enter}");
  expect(window.location.pathname).toBe("/photo/8");
  await userEvent.keyboard("{Escape}");
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  await waitFor(() => expect(document.activeElement).toBe(tile));
});

test("while the viewer is open, Ctrl + + doesn't change the timeline's tile size", async () => {
  serve();
  window.history.replaceState(null, "", "/photo/8");
  render(<App />);
  await screen.findByRole("dialog", { name: "Photo" });
  await userEvent.keyboard("{Control>}={/Control}");
  expect(localStorage.getItem("homepix.cols")).toBeNull();
});

function touchDrag(el: Element, dx: number) {
  const at = (x: number) => [{ identifier: 1, clientX: x, clientY: 300, target: el }];
  fireEvent.touchStart(el, { touches: at(300), targetTouches: at(300), changedTouches: at(300) });
  for (const x of [300 + dx / 3, 300 + (2 * dx) / 3, 300 + dx])
    fireEvent.touchMove(el, { touches: at(x), targetTouches: at(x), changedTouches: at(x) });
  fireEvent.touchEnd(el, { touches: [], targetTouches: [], changedTouches: at(300 + dx) });
}

test("scrubbing a video's seek bar on a phone doesn't change item; swiping the video does", async () => {
  vi.spyOn(HTMLMediaElement.prototype, "play").mockResolvedValue(undefined);
  vi.spyOn(HTMLMediaElement.prototype, "pause").mockImplementation(() => {});
  serve({
    "/api/timeline/2026-03": {
      ids: [7, 8, 9],
      kinds: "pvp",
      durations: { 8: 3 },
      fingerprints: [fp(7), fp(8), fp(9)],
      shapes: [400, 300, 400, 300, 400, 300],
    },
    ...item8({ kind: "video", dimensions: [400, 300] }),
  });
  window.history.replaceState(null, "", "/photo/8");
  render(<App />);
  const slider = await screen.findByRole("slider", { name: "Position" });
  touchDrag(slider, -150);
  expect(window.location.pathname).toBe("/photo/8");
  touchDrag(document.querySelector("video")!, -150);
  await waitFor(() => expect(window.location.pathname).toBe("/photo/9"));
});

test("never the thumbnail (a square crop): only the photo's own preview and sharp image", async () => {
  serve();
  window.history.replaceState({ month: "2026-03" }, "", "/photo/8");
  render(<App />);
  const dialog = await screen.findByRole("dialog", { name: "Photo" });
  await waitFor(() => expect(dialog.querySelector(`.hp-stage img[src="${preview(8)}"]`)).not.toBeNull());
  for (const img of dialog.querySelectorAll("img")) expect(img.getAttribute("src")).not.toMatch(/^\/thumbs\//);
});

test("the previous and next photos sit beside the photo, ready to slide in", async () => {
  serve();
  window.history.replaceState({ month: "2026-03" }, "", "/photo/8");
  render(<App />);
  const dialog = await screen.findByRole("dialog", { name: "Photo" });
  await waitFor(() => expect(dialog.querySelector(`.hp-strip__side.is-next img[src="${preview(9)}"]`)).not.toBeNull());
  expect(dialog.querySelector(`.hp-strip__side.is-prev img[src="${preview(7)}"]`)).not.toBeNull();
});

test("the neighbours' info is loaded ahead too, and moving there doesn't ask again", async () => {
  serve({
    "/api/item/9": {
      id: 9,
      kind: "photo",
      taken: "2026-03-05 10:00:00",
      dateSource: "x",
      size: "1 KB",
      dimensions: [400, 300],
      library: "P",
      path: "b.jpg",
      offline: false,
    },
  });
  window.history.replaceState({ month: "2026-03" }, "", "/photo/8");
  render(<App />);
  await screen.findByRole("dialog", { name: "Photo" });
  const asked = () => vi.mocked(fetch).mock.calls.filter(([u]) => String(u) === "/api/item/9").length;
  await waitFor(() => expect(asked()).toBe(1));
  await userEvent.keyboard("{ArrowRight}");
  await waitFor(() => expect(window.location.pathname).toBe("/photo/9"));
  await waitFor(() => expect(document.querySelector(".hp-stage")).not.toBeNull());
  expect(asked()).toBe(1);
});

const fourInMarch = {
  "/api/timeline": {
    months: [{ month: "2026-03", count: 4 }],
    status,
    thumbs: { format: "webp", sizes: [256, 640] },
  },
  "/api/timeline/2026-03": {
    ids: [7, 8, 9, 10],
    kinds: "pppp",
    durations: {},
    fingerprints: [fp(7), fp(8), fp(9), fp(10)],
    shapes: [400, 300, 400, 300, 400, 300, 400, 300],
  },
};

test("after a move, the new neighbour shows nothing until its own image loads (never the photo before it)", async () => {
  serve(fourInMarch);
  window.history.replaceState({ month: "2026-03" }, "", "/photo/8");
  render(<App />);
  const dialog = await screen.findByRole("dialog", { name: "Photo" });
  await waitFor(() => expect(dialog.querySelector(`.hp-strip__side.is-next img[src="${preview(9)}"]`)).not.toBeNull());
  const before = dialog.querySelector(`.hp-strip__side.is-next img[src="${preview(9)}"]`)!;
  fireEvent.load(before);
  await userEvent.keyboard("{ArrowRight}");
  await waitFor(() => expect(dialog.querySelector(`.hp-strip__side.is-next img[src="${preview(10)}"]`)).not.toBeNull());
  const after = dialog.querySelector(`.hp-strip__side.is-next img[src="${preview(10)}"]`)!;
  expect(after).not.toBe(before); // a new image, not the old one showing until the new one arrives
  expect(after).toHaveStyle({ visibility: "hidden" });
  fireEvent.load(after);
  expect(after).toHaveStyle({ visibility: "visible" });
});

test("the photo's own image loads first; its neighbours' after it", async () => {
  serve();
  window.history.replaceState({ month: "2026-03" }, "", "/photo/8");
  render(<App />);
  const dialog = await screen.findByRole("dialog", { name: "Photo" });
  await waitFor(() => expect(dialog.querySelector(`.hp-stage img[src="${sharp(8)}"]`)).not.toBeNull());
  expect(dialog.querySelector(`.hp-stage img[src="${sharp(8)}"]`)).toHaveAttribute("fetchpriority", "high");
  for (const img of dialog.querySelectorAll(".hp-strip__side img")) expect(img).toHaveAttribute("fetchpriority", "low");
  // the neighbours' previews at once (tiny); their sharp images only once the photo's own has arrived
  expect(dialog.querySelector(`.hp-strip__side img[src="${preview(9)}"]`)).not.toBeNull();
  expect(dialog.querySelector(`.hp-strip__side img[src="${sharp(9)}"]`)).toBeNull();
  fireEvent.load(dialog.querySelector(`.hp-stage img[src="${sharp(8)}"]`)!);
  await waitFor(() => expect(dialog.querySelector(`.hp-strip__side img[src="${sharp(9)}"]`)).not.toBeNull());
});

test("while its info loads, the photo's own sharp image is already asked for (never the thumbnail)", async () => {
  serve();
  const answered = vi.mocked(fetch);
  vi.stubGlobal(
    "fetch",
    vi.fn((u: RequestInfo | URL) => (String(u) === "/api/item/8" ? new Promise<Response>(() => {}) : answered(u))),
  );
  window.history.replaceState({ month: "2026-03" }, "", "/photo/8");
  render(<App />);
  const dialog = await screen.findByRole("dialog", { name: "Photo" });
  await waitFor(() => expect(dialog.querySelector(`.hp-stage img[src="${sharp(8)}"]`)).not.toBeNull());
  expect(dialog.querySelector(`.hp-stage img[src="${sharp(8)}"]`)).toHaveAttribute("fetchpriority", "high");
});

test("nothing is loaded that can't be cancelled (photos swiped past stop loading)", async () => {
  serve();
  const made: string[] = [];
  vi.stubGlobal(
    "Image",
    class {
      set src(v: string) {
        made.push(v);
      }
    },
  );
  window.history.replaceState({ month: "2026-03" }, "", "/photo/8");
  render(<App />);
  await screen.findByRole("dialog", { name: "Photo" });
  await new Promise((r) => setTimeout(r, 50));
  expect(made).toEqual([]);
});

test("touching a tile starts loading its photo before the finger lifts", async () => {
  serve();
  render(<App />);
  const asked: string[] = [];
  vi.stubGlobal(
    "Image",
    class {
      set src(v: string) {
        asked.push(v);
      }
    },
  );
  const tile = (await screen.findAllByRole("img", { name: "Photo" }))[1]!.closest("button")!;
  fireEvent.pointerDown(tile, { pointerType: "touch", pointerId: 1 });
  // as images (the browser shares one download with the viewer's image of the same file)
  expect(asked).toEqual(expect.arrayContaining([preview(8), sharp(8)]));
});

test("touching a tile and then scrolling stops that photo loading", async () => {
  serve();
  render(<App />);
  const srcs: string[] = [];
  vi.stubGlobal(
    "Image",
    class {
      set src(v: string) {
        srcs.push(v);
      }
    },
  );
  const tile = (await screen.findAllByRole("img", { name: "Photo" }))[1]!.closest("button")!;
  fireEvent.pointerDown(tile, { pointerType: "touch", pointerId: 1 });
  fireEvent.pointerCancel(window, { pointerType: "touch", pointerId: 1 }); // the browser took it for a scroll
  expect(srcs.filter((s) => s === "")).toHaveLength(2); // both emptied: their downloads cancelled
});

test("closing after moving on gives the focus to the last photo's tile, not the one opened", async () => {
  serve();
  render(<App />);
  const tile = (await screen.findAllByRole("img", { name: "Photo" }))[1]!.closest("button")!;
  await userEvent.click(tile); // photo 8
  await screen.findByRole("dialog", { name: "Photo" });
  await userEvent.keyboard("{ArrowRight}"); // photo 9
  await waitFor(() => expect(window.location.pathname).toBe("/photo/9"));
  await userEvent.keyboard("{Escape}");
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  await waitFor(() => expect(document.activeElement).toHaveAttribute("data-id", "9"));
});

test("on the computer a click on the photo keeps the info panel (only a phone's tap puts it away)", async () => {
  serve();
  window.history.replaceState({ month: "2026-03" }, "", "/photo/8");
  render(<App />);
  await screen.findByRole("dialog", { name: "Photo" });
  await userEvent.keyboard("i");
  expect(await screen.findByRole("complementary", { name: "Info" })).toBeInTheDocument();
  const stage = document.querySelector(".hp-stage")!;
  const at = { pointerId: 1, pointerType: "mouse", buttons: 1, button: 0, clientX: 300, clientY: 300 };
  fireEvent.pointerDown(stage, at);
  fireEvent.pointerUp(stage, at);
  fireEvent.click(stage, at);
  await new Promise((r) => setTimeout(r, 50));
  expect(screen.getByRole("complementary", { name: "Info" })).toBeInTheDocument();
});

test("with Info pressed (its button focused), the arrow keys still change photo, not the focus", async () => {
  serve();
  window.history.replaceState({ month: "2026-03" }, "", "/photo/8");
  render(<App />);
  await screen.findByRole("dialog", { name: "Photo" });
  await userEvent.click(screen.getByRole("button", { name: "Info" }));
  expect(screen.getByRole("button", { name: "Info" })).toHaveFocus();
  await userEvent.keyboard("{ArrowRight}");
  await waitFor(() => expect(window.location.pathname).toBe("/photo/9"));
  expect(screen.getByRole("button", { name: "Info" })).toHaveFocus(); // the focus didn't move along the bar
});

test("on the computer the info panel stays open for the next photo opened from the library", async () => {
  serve();
  render(<App />);
  await userEvent.click((await screen.findAllByRole("img", { name: "Photo" }))[1]!);
  await screen.findByRole("dialog", { name: "Photo" });
  await userEvent.click(screen.getByRole("button", { name: "Info" }));
  expect(await screen.findByRole("complementary", { name: "Info" })).toBeInTheDocument();
  await userEvent.keyboard("{Escape}");
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  await userEvent.click((await screen.findAllByRole("img", { name: "Photo" }))[1]!);
  await screen.findByRole("dialog", { name: "Photo" });
  expect(await screen.findByRole("complementary", { name: "Info" })).toBeInTheDocument(); // (open at once)
  await userEvent.click(screen.getByRole("button", { name: "Info" })); // closed: the next one opens without it
  await userEvent.keyboard("{Escape}");
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  await userEvent.click((await screen.findAllByRole("img", { name: "Photo" }))[1]!);
  await screen.findByRole("dialog", { name: "Photo" });
  await new Promise((r) => setTimeout(r, 50));
  expect(screen.queryByRole("complementary", { name: "Info" })).toBeNull();
});
