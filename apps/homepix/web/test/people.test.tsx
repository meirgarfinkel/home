// SPDX-License-Identifier: AGPL-3.0-or-later
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { App } from "../src/App.tsx";
import { mockApi } from "./fetch.ts";

const timeline = {
  months: [{ month: "2026-05", count: 2 }],
  status: { state: "idle", done: 0, total: 0, offline: [], unreadable: 0 },
  thumbs: { format: "webp", sizes: [256, 640] },
};
const face = (id: number, person: number | null = null, name: string | null = null) => ({
  id,
  item: id,
  x: 0.1,
  y: 0.1,
  w: 0.2,
  h: 0.2,
  person,
  name,
});
const people = {
  who: 3,
  people: [
    { id: 1, name: "Ann", photos: 12, face: face(5, 1, "Ann") },
    { id: 2, name: "Bob", photos: 1, face: null },
  ],
};
const annPhotos = {
  name: "Ann",
  groups: [
    { key: "2026-05", title: null, ids: [1, 2], kinds: "pp", durations: {}, fingerprints: ["a", "b"], shapes: [] },
  ],
  total: 2,
};

/** The JSON sent with the page's request to path. */
function sent(fetch: ReturnType<typeof mockApi>, path: string): unknown {
  const call = fetch.mock.calls.find((c) => String(c[0]) === path) as unknown as [string, RequestInit] | undefined;
  return call ? JSON.parse(String(call[1].body)) : undefined;
}

function openAt(path: string, routes: Record<string, unknown> = {}) {
  window.history.pushState(null, "", path);
  return mockApi({
    "/api/me": { kind: "owner" },
    "/api/timeline": timeline,
    "/api/people": people,
    "/api/people/1/photos": annPhotos,
    "/api/people/1/faces?best=12": { name: "Ann", count: 7, faces: [face(5, 1, "Ann"), face(6, 1, "Ann")] },
    "/api/changes/last": null,
    ...routes,
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
  window.history.pushState(null, "", "/");
});

test("☰ has People, which opens the People page", async () => {
  openAt("/");
  render(<App />);
  await userEvent.click(await screen.findByRole("button", { name: "Menu" }));
  await userEvent.click(screen.getByRole("menuitem", { name: "People" }));
  expect(window.location.pathname).toBe("/people");
  expect(await screen.findByRole("heading", { name: "People" })).toBeTruthy();
});

test("the People page: Who is this? first, then everyone, most photographed first", async () => {
  openAt("/people");
  render(<App />);
  const tiles = await screen.findAllByRole("link");
  expect(tiles.map((t) => t.textContent)).toEqual(["Who is this?3 to name", "Ann12 photos", "Bob1 photo"]);
});

test("everyone named: the tile says all named; no faces to ask about: no tile", async () => {
  openAt("/people", { "/api/people": { ...people, who: 0 } });
  const { unmount } = render(<App />);
  expect(await screen.findByText("all named")).toBeTruthy();
  unmount();
  openAt("/people", { "/api/people": { ...people, who: null } });
  render(<App />);
  await screen.findByText("Ann");
  expect(screen.queryByText("Who is this?")).toBeNull();
});

test("a person's page shows their photos and what can be done", async () => {
  openAt("/people");
  render(<App />);
  await userEvent.click(await screen.findByRole("link", { name: /Ann/ }));
  expect(window.location.pathname).toBe("/person/1");
  expect(await screen.findByRole("heading", { name: "Ann" })).toBeTruthy();
  for (const label of ["Rename…", "Same person as…", "Forget…"])
    expect(screen.getByRole("button", { name: label })).toBeTruthy();
  expect((await screen.findAllByText("2 photos")).length).toBeGreaterThan(0);
});

test("Forget asks first, and only Forget sends it", async () => {
  const fetch = openAt("/person/1", { "/api/people/1/forget": { ok: true, done: true } });
  render(<App />);
  await userEvent.click(await screen.findByRole("button", { name: "Forget…" }));
  const dialog = await screen.findByRole("dialog");
  expect(within(dialog).getByText("Their faces become unnamed. Undo brings them back.")).toBeTruthy();
  await userEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
  expect(fetch.mock.calls.some(([p]) => String(p).endsWith("/forget"))).toBe(false);
  await userEvent.click(screen.getByRole("button", { name: "Forget…" }));
  await userEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Forget" }));
  expect(fetch.mock.calls.some(([p]) => String(p) === "/api/people/1/forget")).toBe(true);
  expect(window.location.pathname).toBe("/people");
});

test("Rename sends the new name; a name that's taken is offered as it's typed", async () => {
  const fetch = openAt("/person/1", { "/api/people/1/rename": { ok: true, done: true } });
  render(<App />);
  await userEvent.click(await screen.findByRole("button", { name: "Rename…" }));
  const dialog = await screen.findByRole("dialog");
  const field = within(dialog).getByRole("textbox", { name: "Their name" });
  await userEvent.clear(field);
  await userEvent.type(field, "Bo");
  await userEvent.click(within(dialog).getByRole("button", { name: "Bob" }));
  await userEvent.click(within(dialog).getByRole("button", { name: "Rename" }));
  expect(sent(fetch, "/api/people/1/rename")).toEqual({ name: "Bob" });
});

test("Same person as lists everyone else", async () => {
  const fetch = openAt("/person/1", { "/api/people/1/merge": { ok: true, done: true } });
  render(<App />);
  await userEvent.click(await screen.findByRole("button", { name: "Same person as…" }));
  const dialog = await screen.findByRole("dialog");
  expect(within(dialog).queryByRole("button", { name: "Ann" })).toBeNull();
  await userEvent.click(within(dialog).getByRole("button", { name: "Bob" }));
  expect(sent(fetch, "/api/people/1/merge")).toEqual({ into: 2 });
});

test("renaming to someone else's name goes on to them", async () => {
  openAt("/person/1", {
    "/api/people/1/rename": { ok: true, done: true, person: 2 },
    "/api/people/2/photos": { ...annPhotos, name: "Bob" },
  });
  render(<App />);
  await userEvent.click(await screen.findByRole("button", { name: "Rename…" }));
  const field = within(await screen.findByRole("dialog")).getByRole("textbox", { name: "Their name" });
  await userEvent.clear(field);
  await userEvent.type(field, "Bob{Enter}");
  await waitFor(() => expect(window.location.pathname).toBe("/person/2"));
});

test("a person's page shows a few of their faces, and Check all opens them all", async () => {
  openAt("/person/1", { "/api/people/1/faces": { name: "Ann", count: 7, faces: [] } });
  render(<App />);
  const all = await screen.findByRole("link", { name: "Check all 7" });
  expect(document.querySelectorAll(".hp-facestrip img")).toHaveLength(2);
  await userEvent.click(all);
  expect(window.location.pathname).toBe("/person/1/faces");
});
