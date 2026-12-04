// SPDX-License-Identifier: AGPL-3.0-or-later
// Delete in the viewer's menu (to the Trash), and the last change with Undo in the app's menu.
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { App } from "../src/App.tsx";

const status = { state: "idle", done: 0, total: 0, scanning: null, offline: [], unreadable: 0, message: null };
const fp = (i: number) => i.toString(16).padStart(40, "0");

/** A server whose library really loses a deleted photo and gets it back on Undo. */
function serve(me: "owner" | "tailnet" = "owner") {
  let ids = [7, 8, 9];
  let deleted: number[] = [];
  let last: unknown = null;
  const info = (id: number) => ({
    id,
    kind: "photo",
    taken: "2026-03-04 10:00:00",
    dateSource: "x",
    size: "1 KB",
    dimensions: [400, 300],
    library: "P",
    path: `IMG_${id}.jpg`,
    offline: false,
  });
  const json = (body: unknown, status = 200) => Response.json(body, { status });
  const asked: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (u: RequestInfo | URL, init?: RequestInit) => {
      const url = String(u);
      const method = init?.method ?? "GET";
      asked.push(`${method} ${url}`);
      if (url === "/api/me") return json(me === "owner" ? { kind: "owner" } : { kind: "tailnet", name: "Ann" });
      if (url === "/api/timeline")
        return json({
          months: [{ month: "2026-03", count: ids.length }],
          status,
          thumbs: { format: "webp", sizes: [256, 640] },
        });
      if (url === "/api/timeline/2026-03")
        return json({
          ids,
          kinds: "p".repeat(ids.length),
          durations: {},
          fingerprints: ids.map(fp),
          shapes: ids.flatMap(() => [400, 300]),
        });
      const del = /^\/api\/item\/(\d+)\/delete$/.exec(url);
      if (del && method === "POST") {
        const id = Number(del[1]);
        ids = ids.filter((x) => x !== id);
        deleted = [...deleted, id];
        last = { summary: `Deleted IMG_${id}.jpg`, state: "done", canUndo: true, canRedo: false };
        return json({ ok: true, done: true });
      }
      if (url === "/api/changes/undo" && method === "POST") {
        const id = deleted.pop()!;
        ids = [...ids, id].sort();
        last = { summary: `Undo: Deleted IMG_${id}.jpg`, state: "done", canUndo: false, canRedo: true };
        return json({ ok: true, done: true });
      }
      if (url === "/api/changes/last") return json(last);
      const item = /^\/api\/item\/(\d+)$/.exec(url);
      if (item) return json(info(Number(item[1])));
      return new Response("", { status: 404 });
    }),
  );
  return { asked, ids: () => ids };
}

afterEach(() => {
  vi.unstubAllGlobals();
  window.history.replaceState(null, "", "/");
});

/** Opens the viewer's menu ("Photo menu") or the app's; one is open at a time (react-aria names it after its
 * button, so it's found by role alone). */
async function openMenu(name: "Photo menu" | "HomePix menu") {
  const buttons = await screen.findAllByRole("button", { name: "Menu" });
  await userEvent.click(buttons.at(name === "Photo menu" ? -1 : 0)!);
  return screen.findByRole("menu");
}

test.each(["owner", "tailnet"] as const)("the viewer's menu has Delete, last (%s)", async (me) => {
  serve(me);
  window.history.replaceState({ month: "2026-03" }, "", "/photo/8");
  render(<App />);
  await screen.findByRole("dialog", { name: "Photo" });
  const menu = await openMenu("Photo menu");
  const labels = within(menu)
    .getAllByRole("menuitem")
    .map((i) => i.textContent);
  expect(labels.at(-1)).toBe("Delete");
});

test("Delete moves on to the next photo, and the timeline loses it", async () => {
  const api = serve();
  window.history.replaceState({ month: "2026-03" }, "", "/photo/8");
  render(<App />);
  await screen.findByRole("dialog", { name: "Photo" });
  await userEvent.click(within(await openMenu("Photo menu")).getByRole("menuitem", { name: "Delete" }));
  await waitFor(() => expect(window.location.pathname).toBe("/photo/9"));
  expect(api.asked).toContain("POST /api/item/8/delete");
  expect(api.ids()).toEqual([7, 9]);
  await waitFor(() => expect(api.asked.filter((a) => a === "GET /api/timeline").length).toBeGreaterThan(1));
});

test("Delete on the last photo shows the one before", async () => {
  serve();
  window.history.replaceState({ month: "2026-03" }, "", "/photo/9");
  render(<App />);
  await screen.findByRole("dialog", { name: "Photo" });
  await userEvent.click(within(await openMenu("Photo menu")).getByRole("menuitem", { name: "Delete" }));
  await waitFor(() => expect(window.location.pathname).toBe("/photo/8"));
});

test("the app's menu says what was deleted, with Undo; Undo brings it back", async () => {
  const api = serve();
  window.history.replaceState({ month: "2026-03" }, "", "/photo/8");
  render(<App />);
  await screen.findByRole("dialog", { name: "Photo" });
  await userEvent.click(within(await openMenu("Photo menu")).getByRole("menuitem", { name: "Delete" }));
  await waitFor(() => expect(window.location.pathname).toBe("/photo/9"));
  await userEvent.keyboard("{Escape}");
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  const menu = await openMenu("HomePix menu");
  expect(within(menu).getByText("Deleted IMG_8.jpg")).toBeInTheDocument();
  await userEvent.click(within(menu).getByRole("menuitem", { name: "Undo" }));
  await waitFor(() => expect(api.ids()).toEqual([7, 8, 9]));
  expect(api.asked).toContain("POST /api/changes/undo");
  const after = await openMenu("HomePix menu");
  await waitFor(() => expect(within(after).getByRole("menuitem", { name: "Redo" })).toBeInTheDocument());
});

test("no tooltips in the menus", async () => {
  serve();
  window.history.replaceState({ month: "2026-03" }, "", "/photo/8");
  render(<App />);
  await screen.findByRole("dialog", { name: "Photo" });
  await openMenu("Photo menu");
  // (an empty title, as React Aria gives a field so the browser shows none, is no tooltip)
  expect(document.querySelectorAll('[title]:not([title=""])')).toHaveLength(0);
});

test("a Delete the computer couldn't do says why, and stays on the photo", async () => {
  serve();
  const answered = vi.mocked(fetch);
  vi.stubGlobal(
    "fetch",
    vi.fn((u: RequestInfo | URL, init?: RequestInit) =>
      String(u) === "/api/item/8/delete"
        ? Promise.resolve(
            Response.json({ detail: "Couldn't delete IMG_8.jpg: There's no Trash on that drive" }, { status: 409 }),
          )
        : answered(u, init),
    ),
  );
  window.history.replaceState({ month: "2026-03" }, "", "/photo/8");
  render(<App />);
  await screen.findByRole("dialog", { name: "Photo" });
  await userEvent.click(within(await openMenu("Photo menu")).getByRole("menuitem", { name: "Delete" }));
  expect(await screen.findByText("Couldn't delete IMG_8.jpg: There's no Trash on that drive")).toBeInTheDocument();
  expect(window.location.pathname).toBe("/photo/8");
});
