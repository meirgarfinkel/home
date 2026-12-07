// SPDX-License-Identifier: AGPL-3.0-or-later
import { render, screen, waitFor } from "@testing-library/react";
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
  item: 100 + id,
  x: 0.1,
  y: 0.1,
  w: 0.2,
  h: 0.2,
  person,
  name,
});
const who = {
  groups: [
    { tier: "new", like: null, faces: [face(1), face(2), face(3)] },
    { tier: "known", like: "Ann", faces: [face(4), face(5)] },
  ],
  names: ["Ann", "Bob"],
};
const done = { ok: true, done: true };

function sent(fetch: ReturnType<typeof mockApi>, path: string): unknown {
  const call = fetch.mock.calls.find((c) => String(c[0]) === path) as unknown as [string, RequestInit] | undefined;
  return call ? JSON.parse(String(call[1].body)) : undefined;
}

function openAt(path: string, routes: Record<string, unknown> = {}) {
  window.history.pushState(null, "", path);
  return mockApi({
    "/api/me": { kind: "owner" },
    "/api/timeline": timeline,
    "/api/people": { who: 2, people: [{ id: 1, name: "Ann", photos: 3, face: null }] },
    "/api/people/who": who,
    "/api/changes/last": null,
    "/api/people/name": done,
    "/api/people/confirm": done,
    "/api/people/hide": done,
    "/api/people/not": done,
    ...routes,
  });
}

const tile = (n: number) => screen.getByRole("button", { name: `Face ${n}` });

afterEach(() => {
  vi.unstubAllGlobals();
  window.history.pushState(null, "", "/");
});

test("one group at a time, nothing ticked; ticked faces are named with Enter", async () => {
  const fetch = openAt("/who", { "/api/people/follow-up?name=Carol": { faces: [] } });
  render(<App />);
  expect(await screen.findByRole("heading", { name: "Someone new?" })).toBeTruthy();
  expect(screen.getByText("Select the faces of one person")).toBeTruthy();
  expect(screen.getAllByRole("button", { name: /^Face \d$/ })).toHaveLength(3);
  expect(tile(1).getAttribute("aria-pressed")).toBe("false");
  await userEvent.click(tile(1));
  await userEvent.click(tile(3));
  expect(screen.getByRole("button", { name: "Name 2 faces" })).toBeTruthy();
  await userEvent.type(screen.getByRole("textbox", { name: "Their name" }), "Carol{Enter}");
  await waitFor(() => expect(sent(fetch, "/api/people/name")).toEqual({ faces: [1, 3], name: "Carol" }));
});

test("a group that looks like someone has their name filled in", async () => {
  openAt("/who");
  render(<App />);
  await userEvent.click(await screen.findByRole("button", { name: "Skip" }));
  expect(await screen.findByText(/^Looks like Ann$/)).toBeTruthy();
  expect((screen.getByRole("textbox", { name: "Their name" }) as HTMLInputElement).value).toBe("Ann");
});

test("after naming, the follow-up: Is this Carol?; No pictures of Carol here says the rest aren't", async () => {
  const fetch = openAt("/who", { "/api/people/follow-up?name=Carol": { faces: [face(7), face(8)] } });
  render(<App />);
  await screen.findByText(/^Someone new\?$/);
  await userEvent.click(tile(1));
  await userEvent.type(screen.getByRole("textbox", { name: "Their name" }), "Carol{Enter}");
  expect(await screen.findByRole("heading", { name: "Is this Carol?" })).toBeTruthy();
  expect(screen.getByText("Select the ones that are Carol, then press Enter.")).toBeTruthy();
  await userEvent.click(tile(2));
  await userEvent.click(screen.getByRole("button", { name: "No pictures of Carol here" }));
  await waitFor(() => expect(sent(fetch, "/api/people/confirm")).toEqual({ yes: [8], no: [7], name: "Carol" }));
});

test("No one I know hides the ticked, or the whole group when none is", async () => {
  const fetch = openAt("/who");
  render(<App />);
  await userEvent.click(await screen.findByRole("button", { name: "No one I know" }));
  await waitFor(() => expect(sent(fetch, "/api/people/hide")).toEqual({ faces: [1, 2, 3] }));
});

test("someone's faces: Not Ann on the ticked", async () => {
  const fetch = openAt("/person/1/faces", {
    "/api/people/1/faces": { name: "Ann", faces: [face(4, 1, "Ann"), face(5, 1, "Ann")] },
  });
  render(<App />);
  expect(await screen.findByText("2 faces. Select the faces that aren't them.")).toBeTruthy();
  await userEvent.click(tile(2));
  await userEvent.click(screen.getByRole("button", { name: "Not Ann" }));
  await waitFor(() => expect(sent(fetch, "/api/people/not")).toEqual({ faces: [5], person: 1 }));
});

test("Skip goes round the groups again once every one was skipped", async () => {
  openAt("/who");
  render(<App />);
  await screen.findByText(/^Someone new\?$/);
  for (const expected of [/^Looks like Ann$/, /^Someone new\?$/, /^Looks like Ann$/]) {
    await userEvent.click(screen.getByRole("button", { name: "Skip" }));
    expect(await screen.findByText(expected)).toBeTruthy();
  }
});

test("a tap on a name offered names the ticked faces", async () => {
  const fetch = openAt("/who", { "/api/people/follow-up?name=Bob": { faces: [] } });
  render(<App />);
  await screen.findByText(/^Someone new\?$/);
  await userEvent.click(tile(2));
  await userEvent.type(screen.getByRole("textbox", { name: "Their name" }), "Bo");
  await userEvent.click(screen.getByRole("button", { name: "Bob" }));
  await waitFor(() => expect(sent(fetch, "/api/people/name")).toEqual({ faces: [2], name: "Bob" }));
});

test("a face's photo opens over the page, which is as it was on coming back", async () => {
  openAt("/who", {
    "/api/people/follow-up?name=Carol": { faces: [face(7), face(8)] },
    "/api/item/107": { id: 107, taken: "2026-05-01 10:00:00", kind: "photo" },
  });
  render(<App />);
  await screen.findByText(/^Someone new\?$/);
  await userEvent.click(tile(1));
  await userEvent.type(screen.getByRole("textbox", { name: "Their name" }), "Carol{Enter}");
  await screen.findByRole("heading", { name: "Is this Carol?" });
  await userEvent.dblClick(tile(1));
  expect(window.location.pathname).toBe("/photo/107");
  expect(screen.getByRole("heading", { name: "Is this Carol?" })).toBeTruthy();
});

test("a group that might be someone offers their name, which names the ticked", async () => {
  const fetch = openAt("/who", {
    "/api/people/who": { groups: [{ tier: "maybe", like: "Ann", faces: [face(1), face(2)] }], names: ["Ann"] },
    "/api/people/follow-up?name=Ann": { faces: [] },
  });
  render(<App />);
  expect(await screen.findByRole("heading", { name: "Might be Ann" })).toBeTruthy();
  await userEvent.click(tile(2));
  await userEvent.click(screen.getByRole("button", { name: "Ann" }));
  await waitFor(() => expect(sent(fetch, "/api/people/name")).toEqual({ faces: [2], name: "Ann" }));
});

test("someone's faces: what can be done shows once a face is ticked", async () => {
  openAt("/person/1/faces", {
    "/api/people/1/faces": { name: "Ann", count: 2, faces: [face(4, 1, "Ann"), face(5, 1, "Ann")] },
  });
  render(<App />);
  await screen.findByText("2 faces. Select the faces that aren't them.");
  expect(screen.queryByRole("button", { name: "Not Ann" })).toBeNull();
  await userEvent.click(tile(1));
  expect(screen.getByRole("button", { name: "Not Ann" })).toBeTruthy();
});

test("the next group starts at the top, however far down the last was scrolled", async () => {
  openAt("/who");
  render(<App />);
  await screen.findByRole("heading", { name: "Someone new?" });
  const scroller = document.querySelector(".hp-people-scroll") as HTMLElement;
  let top = 0;
  Object.defineProperty(scroller, "scrollTop", { get: () => top, set: (v: number) => (top = v), configurable: true });
  scroller.scrollTop = 500;
  await userEvent.click(screen.getByRole("button", { name: "Skip" }));
  await screen.findByRole("heading", { name: "Looks like Ann" });
  expect(scroller.scrollTop).toBe(0);
});

test("Who is this?: a shift-click selects the faces between", async () => {
  openAt("/who");
  render(<App />);
  expect(await screen.findByRole("heading", { name: "Someone new?" })).toBeTruthy();
  const user = userEvent.setup();
  await user.click(tile(1));
  await user.keyboard("{Shift>}");
  await user.click(tile(3));
  await user.keyboard("{/Shift}");
  expect([1, 2, 3].map((n) => tile(n).getAttribute("aria-pressed"))).toEqual(["true", "true", "true"]);
});
