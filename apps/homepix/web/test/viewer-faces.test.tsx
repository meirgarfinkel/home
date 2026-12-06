// SPDX-License-Identifier: AGPL-3.0-or-later
// Faces in the viewer (people, slice 3): boxes on the photo, a tap names or fixes one, who's in it in the info.
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { App } from "../src/App.tsx";
import { Stage } from "../src/viewer/Stage.tsx";

const status = { state: "idle", done: 0, total: 0, scanning: null, offline: [], unreadable: 0, message: null };
const fp = (i: number) => i.toString(16).padStart(40, "0");
const face = (id: number, person: number | null = null, name: string | null = null, x = 0.1) => ({
  id,
  item: 8,
  x,
  y: 0.2,
  w: 0.2,
  h: 0.2,
  person,
  name,
});
const NEVER = Symbol("never answers");
const info = (id: number, kind = "photo") => ({
  id,
  kind,
  taken: "2026-03-04 10:00:00",
  dateSource: "x",
  size: "1 KB",
  dimensions: [400, 300],
  library: "P",
  path: "a.jpg",
  offline: false,
});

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
    "/api/item/7": info(7),
    "/api/item/8": info(8),
    "/api/item/9": info(9),
    "/api/item/8/faces": { faces: [face(5, 1, "Ann", 0.6), face(7)] },
    "/api/people": {
      who: 0,
      people: [
        { id: 1, name: "Ann", photos: 3, face: null },
        { id: 2, name: "Bob", photos: 1, face: null },
      ],
    },
    "/api/changes/last": null,
    "/api/people/name": { ok: true, done: true },
    "/api/people/not": { ok: true, done: true },
    "/api/people/hide": { ok: true, done: true },
    ...extra,
  };
  const fetch = vi.fn(async (u: RequestInfo | URL) => {
    const v = routes[String(u)];
    if (v === NEVER) return new Promise<Response>(() => {});
    if (v instanceof Response) return v;
    return String(u) in routes ? Response.json(v) : new Response("", { status: 404 });
  });
  vi.stubGlobal("fetch", fetch);
  window.history.replaceState(null, "", "/photo/8");
  return fetch;
}

function sent(fetch: ReturnType<typeof serve>, path: string): unknown {
  const call = fetch.mock.calls.find((c) => String(c[0]) === path) as unknown as [string, RequestInit] | undefined;
  return call ? JSON.parse(String(call[1].body)) : undefined;
}

const asked = (fetch: ReturnType<typeof serve>, path: string) =>
  fetch.mock.calls.filter((c) => String(c[0]) === path).length;

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  localStorage.clear();
  window.history.replaceState(null, "", "/");
});

async function showFaces() {
  render(<App />);
  await userEvent.click(await screen.findByRole("button", { name: "Faces" }));
}

test("Faces shows a box on each face, named or Who is this?", async () => {
  serve();
  await showFaces();
  expect(await screen.findByRole("button", { name: "Ann" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Who is this?" })).toBeInTheDocument();
  expect(screen.getByText("Who is this?", { selector: ".hp-face__label" })).toBeInTheDocument();
});

test("N turns the boxes on and off, and it's remembered", async () => {
  serve();
  render(<App />);
  await screen.findByRole("button", { name: "Faces" });
  await userEvent.keyboard("n");
  expect(await screen.findByRole("button", { name: "Ann" })).toBeInTheDocument();
  expect(localStorage.getItem("homepix.faces")).toBe("1");
  await userEvent.keyboard("n");
  expect(screen.queryByRole("button", { name: "Ann" })).toBeNull();
  expect(localStorage.getItem("homepix.faces")).toBe("0");
});

test("the last photo's faces never show on the next", async () => {
  serve({ "/api/item/9/faces": NEVER });
  await showFaces();
  await screen.findByRole("button", { name: "Ann" });
  await userEvent.keyboard("{ArrowRight}");
  await waitFor(() => expect(window.location.pathname).toBe("/photo/9"));
  expect(screen.queryByRole("button", { name: "Ann" })).toBeNull();
});

test("no faces or a failed request: nothing shown, and the viewer still works", async () => {
  serve({ "/api/item/8/faces": { faces: [] } });
  const { unmount } = render(<App />);
  await userEvent.click(await screen.findByRole("button", { name: "Faces" }));
  await waitFor(() => expect(document.querySelectorAll(".hp-face")).toHaveLength(0));
  expect(screen.queryByText(/faces/i)).toBeNull();
  unmount();
  serve({ "/api/item/8/faces": new Response("", { status: 500 }) });
  render(<App />);
  await screen.findByRole("button", { name: "Faces" });
  await userEvent.click(screen.getByRole("button", { name: "Info" }));
  expect(await screen.findByRole("complementary", { name: "Info" })).toBeInTheDocument();
  expect(document.querySelectorAll(".hp-face")).toHaveLength(0);
});

test("a video has no Faces button", async () => {
  vi.spyOn(HTMLMediaElement.prototype, "play").mockResolvedValue(undefined);
  serve({
    "/api/timeline/2026-03": {
      ids: [7, 8, 9],
      kinds: "pvp",
      durations: { 8: 5 },
      fingerprints: [fp(7), fp(8), fp(9)],
      shapes: [400, 300, 400, 300, 400, 300],
    },
    "/api/item/8": info(8, "video"),
  });
  render(<App />);
  await screen.findByRole("dialog", { name: "Photo" });
  await screen.findByRole("button", { name: "Info" });
  expect(screen.queryByRole("button", { name: "Faces" })).toBeNull();
});

test("the boxes are inside the zoomed layer, their line scaled back", () => {
  const view = render(
    <Stage
      size={{ w: 4000, h: 3000 }}
      src={(level) => `/s-${level}`}
      canFull
      alt="Photo"
      box={{ w: 400, h: 300 }}
      onSwipe={() => {}}
      overlay={<i className="probe" />}
    />,
  );
  const layer = view.container.querySelector<HTMLElement>(".hp-stage__layer")!;
  expect(layer.querySelector(".probe")).not.toBeNull();
  expect(Number(layer.style.getPropertyValue("--hp-unscale"))).toBeCloseTo(10);
});

test("the info panel lists the people in the photo", async () => {
  serve({ "/api/item/8/faces": { faces: [face(5, 1, "Ann"), face(6, 2, "Bob"), face(7), face(9, 1, "Ann")] } });
  render(<App />);
  await userEvent.click(await screen.findByRole("button", { name: "Info" }));
  const panel = await screen.findByRole("complementary", { name: "Info" });
  expect(await within(panel).findByText("People")).toBeInTheDocument();
  expect(within(panel).getByRole("link", { name: "Ann" }).getAttribute("href")).toBe("/person/1");
  expect(within(panel).getByRole("link", { name: "Bob" }).getAttribute("href")).toBe("/person/2");
  await userEvent.click(within(panel).getByRole("link", { name: "Bob" }));
  expect(window.location.pathname).toBe("/person/2");
});

test("no one named in the photo: no People in the info", async () => {
  serve({ "/api/item/8/faces": { faces: [face(7)] } });
  render(<App />);
  await userEvent.click(await screen.findByRole("button", { name: "Info" }));
  const panel = await screen.findByRole("complementary", { name: "Info" });
  await within(panel).findByText("Size");
  expect(within(panel).queryByText("People")).toBeNull();
});
