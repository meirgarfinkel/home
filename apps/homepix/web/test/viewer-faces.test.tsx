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
let named = true; // (Not Ann, in the server: face 5 is unnamed)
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
    "/api/item/8/faces": () => ({ faces: [named ? face(5, 1, "Ann", 0.6) : face(5, null, null, 0.6), face(7)] }),
    "/api/people": {
      who: 0,
      people: [
        { id: 1, name: "Ann", photos: 3, face: null },
        { id: 2, name: "Bob", photos: 1, face: null },
      ],
    },
    "/api/changes/last": null,
    "/api/people/name": { ok: true, done: true },
    "/api/people/not": () => {
      named = false;
      return { ok: true, done: true };
    },
    "/api/people/hide": { ok: true, done: true },
    ...extra,
  };
  const fetch = vi.fn(async (u: RequestInfo | URL) => {
    const v = routes[String(u)];
    if (v === NEVER) return new Promise<Response>(() => {});
    if (v instanceof Response) return v;
    if (typeof v === "function") return Response.json(await v());
    return String(u) in routes ? Response.json(v) : new Response("", { status: 404 });
  });
  vi.stubGlobal("fetch", fetch);
  named = true;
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
  expect(screen.getByText("Who is this?", { selector: ".hp-facebox__label" })).toBeInTheDocument();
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
  await waitFor(() => expect(document.querySelectorAll(".hp-facebox")).toHaveLength(0));
  expect(screen.queryByText(/faces/i)).toBeNull();
  unmount();
  serve({ "/api/item/8/faces": new Response("", { status: 500 }) });
  render(<App />);
  await screen.findByRole("button", { name: "Faces" });
  await userEvent.click(screen.getByRole("button", { name: "Info" }));
  expect(await screen.findByRole("complementary", { name: "Info" })).toBeInTheDocument();
  expect(document.querySelectorAll(".hp-facebox")).toHaveLength(0);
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

test("a tap on an unnamed face asks who it is, and Enter names it", async () => {
  const fetch = serve();
  await showFaces();
  await userEvent.click(await screen.findByRole("button", { name: "Who is this?" }));
  const dialog = await screen.findByRole("dialog", { name: "Who is this?" });
  await userEvent.type(within(dialog).getByRole("textbox", { name: "Their name" }), "Nora{Enter}");
  await waitFor(() => expect(sent(fetch, "/api/people/name")).toEqual({ faces: [7], name: "Nora" }));
  expect(localStorage.getItem("homepix.faces")).toBe("1"); // (the N in Nora didn't turn the boxes off)
  expect(screen.getByRole("button", { name: "Ann" })).toBeInTheDocument();
});

test("a named face: Ann's photos opens her page", async () => {
  serve({ "/api/people/1/photos": { name: "Ann", groups: [], total: 0 } });
  await showFaces();
  await userEvent.click(await screen.findByRole("button", { name: "Ann" }));
  const dialog = await screen.findByRole("dialog", { name: "Ann" });
  await userEvent.click(within(dialog).getByRole("button", { name: "Ann's photos" }));
  await waitFor(() => expect(window.location.pathname).toBe("/person/1"));
});

test("a named face: Not Ann; the box then asks who it is", async () => {
  const fetch = serve();
  await showFaces();
  await userEvent.click(await screen.findByRole("button", { name: "Ann" }));
  await userEvent.click(
    within(await screen.findByRole("dialog", { name: "Ann" })).getByRole("button", { name: "Not Ann" }),
  );
  await waitFor(() => expect(sent(fetch, "/api/people/not")).toEqual({ faces: [5], person: 1 }));
  await waitFor(() => expect(screen.queryByRole("button", { name: "Ann" })).toBeNull());
  expect(screen.getAllByRole("button", { name: "Who is this?" })).toHaveLength(2);
});

test("a named face: No one I know", async () => {
  const fetch = serve();
  await showFaces();
  await userEvent.click(await screen.findByRole("button", { name: "Ann" }));
  await userEvent.click(
    within(await screen.findByRole("dialog", { name: "Ann" })).getByRole("button", { name: "No one I know" }),
  );
  await waitFor(() => expect(sent(fetch, "/api/people/hide")).toEqual({ faces: [5] }));
});

test("a named face: Someone else… names it another", async () => {
  const fetch = serve();
  await showFaces();
  await userEvent.click(await screen.findByRole("button", { name: "Ann" }));
  await userEvent.click(
    within(await screen.findByRole("dialog", { name: "Ann" })).getByRole("button", { name: "Someone else…" }),
  );
  const dialog = await screen.findByRole("dialog", { name: "Who is this?" });
  await userEvent.type(within(dialog).getByRole("textbox", { name: "Their name" }), "Bob{Enter}");
  await waitFor(() => expect(sent(fetch, "/api/people/name")).toEqual({ faces: [5], name: "Bob" }));
});

test("after a change the faces are asked for again, and Undo shows", async () => {
  const fetch = serve();
  await showFaces();
  await screen.findByRole("button", { name: "Ann" });
  const faces = asked(fetch, "/api/item/8/faces");
  const changes = asked(fetch, "/api/changes/last");
  await userEvent.click(screen.getByRole("button", { name: "Ann" }));
  await userEvent.click(
    within(await screen.findByRole("dialog", { name: "Ann" })).getByRole("button", { name: "Not Ann" }),
  );
  await waitFor(() => expect(asked(fetch, "/api/item/8/faces")).toBeGreaterThan(faces));
  expect(asked(fetch, "/api/changes/last")).toBeGreaterThan(changes);
});

test("with a face's dialog open, Escape closes the dialog and the arrows don't change photo", async () => {
  serve();
  await showFaces();
  await userEvent.click(await screen.findByRole("button", { name: "Ann" }));
  await screen.findByRole("dialog", { name: "Ann" });
  await userEvent.keyboard("{ArrowRight}");
  expect(window.location.pathname).toBe("/photo/8");
  await userEvent.keyboard("{Escape}");
  await waitFor(() => expect(screen.queryByRole("dialog", { name: "Ann" })).toBeNull());
  expect(window.location.pathname).toBe("/photo/8");
  expect(screen.getByRole("dialog", { name: "Photo" })).toBeInTheDocument();
});

test("opened from Ann's page, Not Ann keeps the photo on screen; her page is asked again on closing", async () => {
  let theirs = [7, 8, 9];
  const fetch = serve({
    "/api/people/1/photos": () => ({
      name: "Ann",
      groups: [
        {
          key: "2026-03",
          title: null,
          ids: theirs,
          kinds: "ppp",
          durations: {},
          fingerprints: theirs.map(fp),
          shapes: [],
        },
      ],
      total: theirs.length,
    }),
  });
  window.history.replaceState({ person: "1", month: "2026-03" }, "", "/photo/8");
  await showFaces();
  await userEvent.click(await screen.findByRole("button", { name: "Ann" }));
  theirs = [7, 9];
  fetch.mockClear();
  await userEvent.click(
    within(await screen.findByRole("dialog", { name: "Ann" })).getByRole("button", { name: "Not Ann" }),
  );
  await waitFor(() => expect(screen.getAllByRole("button", { name: "Who is this?" })).toHaveLength(2));
  await new Promise((r) => setTimeout(r, 50));
  expect(document.querySelector(".hp-stage")).not.toBeNull();
  expect(screen.getAllByRole("button", { name: "Who is this?" })).toHaveLength(2);
  expect(asked(fetch, "/api/people/1/photos")).toBe(0);
  await userEvent.keyboard("{Escape}");
  await waitFor(() => expect(window.location.pathname).toBe("/person/1"));
  await waitFor(() => expect(asked(fetch, "/api/people/1/photos")).toBeGreaterThan(0));
});

test("Back pressed before the change is done: their page is asked again once it is", async () => {
  let theirs = [7, 8, 9];
  let finish = () => {};
  const fetch = serve({
    "/api/people/1/photos": () => ({
      name: "Ann",
      groups: [
        {
          key: "2026-03",
          title: null,
          ids: theirs,
          kinds: "ppp",
          durations: {},
          fingerprints: theirs.map(fp),
          shapes: [],
        },
      ],
      total: theirs.length,
    }),
    "/api/people/not": () =>
      new Promise((resolve) => {
        finish = () => resolve({ ok: true, done: true });
      }),
  });
  window.history.replaceState({ person: "1", month: "2026-03" }, "", "/photo/8");
  await showFaces();
  await userEvent.click(await screen.findByRole("button", { name: "Ann" }));
  await userEvent.click(
    within(await screen.findByRole("dialog", { name: "Ann" })).getByRole("button", { name: "Not Ann" }),
  );
  await userEvent.keyboard("{Escape}");
  await waitFor(() => expect(window.location.pathname).toBe("/person/1"));
  theirs = [7, 9];
  fetch.mockClear();
  finish();
  await waitFor(() => expect(asked(fetch, "/api/people/1/photos")).toBeGreaterThan(0));
});
