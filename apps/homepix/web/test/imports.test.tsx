// SPDX-License-Identifier: AGPL-3.0-or-later
// Imports in Settings: each import's line, the form (new and edit), its problems and the leave-out question,
// Review, and what a phone sees.
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import type { ImportInfo, Me } from "../src/api.ts";
import { Imports } from "../src/settings/Imports.tsx";
import { importLine } from "../src/settings/imports.ts";

afterEach(() => vi.unstubAllGlobals());

const owner: Me = { kind: "owner" };
const visitor: Me = { kind: "tailnet", login: "zoe@example.com", name: "Zoe", device: "pixel" };
const NOW = new Date(2026, 11, 3, 12, 0, 0);

const inbox: ImportInfo = {
  id: 7,
  name: "iCloud photos",
  comesFrom: "/home/x/iCloud Photos",
  comesFromLabel: "iCloud Photos",
  goesInto: "Pictures/iCloud",
  goesIntoPath: "/home/x/Pictures/iCloud",
  tidy: false,
  emptyAfter: true,
  askFirst: false,
  paused: false,
  checked: "2026-12-03 10:42:00",
  imported: "2026-12-01 09:00:00",
  importedCount: 37,
  waiting: null,
  pending: 0,
  phone: false,
};

const zoes: ImportInfo = {
  ...inbox,
  id: 9,
  name: "Zoe's phone",
  comesFrom: "/home/x/.local/share/homepix/phones/1",
  comesFromLabel: "Zoe's phone",
  goesInto: "Pictures/Zoe's phone",
  phone: true,
};

type Handler = (init: RequestInit | undefined) => unknown;

/** Answers the page's calls; a function answers from the request (and may answer differently each time). */
function api(routes: Record<string, unknown | Handler>) {
  const calls: { path: string; method: string; body: unknown }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = String(input);
      const method = init?.method ?? "GET";
      calls.push({ path, method, body: init?.body ? JSON.parse(String(init.body)) : undefined });
      const route = routes[`${method} ${path}`] ?? routes[path];
      if (route === undefined) return new Response("not found", { status: 404 });
      const answer = typeof route === "function" ? (route as Handler)(init) : route;
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
  return calls;
}

test("each import's line says what it's doing", () => {
  expect(importLine(inbox, NOW)).toBe("Checked 10:42 · last imported 37 on 1 Dec");
  expect(importLine({ ...inbox, imported: null, importedCount: null }, NOW)).toBe("Checked 10:42");
  expect(importLine({ ...inbox, checked: null, imported: null }, NOW)).toBe("Not checked yet");
  expect(importLine({ ...inbox, paused: true }, NOW)).toBe("Paused");
  expect(
    importLine({ ...inbox, waiting: "The folder it imports from isn't connected. Is its drive plugged in?" }, NOW),
  ).toBe("Waiting: The folder it imports from isn't connected. Is its drive plugged in?");
  expect(importLine({ ...inbox, pending: 12 }, NOW)).toBe("12 new, waiting for you to review");
  expect(importLine({ ...inbox, pending: 1 }, NOW)).toBe("1 new, waiting for you to review");
});

test("the owner sees each import with its folders and buttons", async () => {
  api({ "/api/imports": [inbox] });
  render(<Imports me={owner} onChanged={() => {}} />);
  expect(await screen.findByText("iCloud photos")).toBeInTheDocument();
  expect(screen.getByText("/home/x/iCloud Photos → Pictures/iCloud")).toBeInTheDocument();
  for (const name of ["Edit", "Pause", "Check now", "Import from a folder"])
    expect(screen.getByRole("button", { name })).toBeInTheDocument();
});

test("a phone sees Set up imports on the computer, and no Edit or Import from a folder", async () => {
  api({ "/api/imports": [{ ...inbox, paused: true }] });
  render(<Imports me={visitor} onChanged={() => {}} />);
  expect(await screen.findByText("Set up imports on the computer")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Edit" })).toBeNull();
  expect(screen.queryByRole("button", { name: "Import from a folder" })).toBeNull();
  expect(screen.getByRole("button", { name: "Resume" })).toBeInTheDocument();
});

test("Pause sends paused and reloads", async () => {
  const calls = api({ "/api/imports": [inbox], "/api/imports/7/pause": { ok: true } });
  render(<Imports me={visitor} onChanged={() => {}} />);
  await userEvent.click(await screen.findByRole("button", { name: "Pause" }));
  expect(calls.find((c) => c.path === "/api/imports/7/pause")?.body).toEqual({ paused: true });
});

test("Import from a folder: the steps in order, the name filled in from the folder, Start importing", async () => {
  const calls = api({
    "/api/imports": [],
    "POST /api/imports/pick-from": { result: "chosen", path: "/home/x/Inbox" },
    "POST /api/imports/pick-into": { result: "chosen", path: "/home/x/Pictures/Inbox" },
    "POST /api/imports": { ok: true, id: 1 },
  });
  render(<Imports me={owner} onChanged={() => {}} />);
  await userEvent.click(await screen.findByRole("button", { name: "Import from a folder" }));
  const dialog = await screen.findByRole("dialog", { name: "Import from a folder" });
  const text = dialog.textContent ?? "";
  const steps = ["1. Which folder do new photos arrive in?", "2. Where in your library should they go?", "3. Name"];
  expect(steps.map((s) => text.indexOf(s))).toEqual([...steps.map((s) => text.indexOf(s))].sort((a, b) => a - b));
  expect(steps.every((s) => text.includes(s))).toBe(true);
  expect(within(dialog).getAllByText("No folder chosen")).toHaveLength(2);
  for (const words of [
    "Rename by date and sort into year folders",
    "Move photos instead of copying them",
    "Turn off for iCloud or other syncing folders, or they'll be deleted there too.",
    "Let me choose which photos to import each time",
  ])
    expect(within(dialog).getByText(words)).toBeInTheDocument();
  const [from, into] = within(dialog).getAllByRole("button", { name: "Choose folder…" });
  await userEvent.click(from!);
  expect(await within(dialog).findByText("/home/x/Inbox")).toBeInTheDocument();
  expect(within(dialog).getByRole("textbox", { name: "3. Name" })).toHaveValue("Inbox"); // (from the folder)
  await userEvent.click(into!);
  expect(await within(dialog).findByText("/home/x/Pictures/Inbox")).toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole("button", { name: "Start importing" }));
  const saved = calls.find((c) => c.path === "/api/imports" && c.method === "POST");
  expect(saved?.body).toEqual({
    name: "Inbox",
    comesFrom: "/home/x/Inbox",
    goesInto: "/home/x/Pictures/Inbox",
    tidy: false,
    emptyAfter: true,
    askFirst: false,
    confirmLeaveOut: false,
  });
  await vi.waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
});

test("a problem is shown in the form", async () => {
  api({ "/api/imports": [inbox], "PUT /api/imports/7": { problem: '"Phone" already imports from that folder.' } });
  render(<Imports me={owner} onChanged={() => {}} />);
  await userEvent.click(await screen.findByRole("button", { name: "Edit" }));
  const dialog = await screen.findByRole("dialog", { name: "Change import" });
  await userEvent.click(within(dialog).getByRole("button", { name: "Save changes" }));
  expect(await within(dialog).findByText('"Phone" already imports from that folder.')).toBeInTheDocument();
});

test("a Comes from inside the library asks before leaving it out", async () => {
  let n = 0;
  const calls = api({
    "/api/imports": [inbox],
    "PUT /api/imports/7": () =>
      n++ === 0 ? { confirm: "That folder is inside Pictures. HomePix will leave it out…" } : { ok: true, id: 7 },
  });
  render(<Imports me={owner} onChanged={() => {}} />);
  await userEvent.click(await screen.findByRole("button", { name: "Edit" }));
  const dialog = await screen.findByRole("dialog", { name: "Change import" });
  await userEvent.click(within(dialog).getByRole("button", { name: "Save changes" }));
  expect(await within(dialog).findByText("That folder is inside Pictures. HomePix will leave it out…")).toBeVisible();
  await userEvent.click(within(dialog).getByRole("button", { name: "Continue" }));
  const puts = calls.filter((c) => c.method === "PUT");
  expect(puts.map((c) => (c.body as { confirmLeaveOut: boolean }).confirmLeaveOut)).toEqual([false, true]);
});

test("Review: untick one, Import sends what was unticked", async () => {
  const calls = api({
    "/api/imports": [{ ...inbox, askFirst: true, pending: 2 }],
    "/api/imports/7/review": {
      files: [
        { path: "/in/a.jpg", goesTo: "Pictures/iCloud/a.jpg", kind: "photo" },
        { path: "/in/b.mp4", goesTo: "Pictures/iCloud/b.mp4", kind: "video" },
      ],
    },
    "POST /api/imports/7/review": { ok: true },
  });
  render(<Imports me={visitor} onChanged={() => {}} />);
  await userEvent.click(await screen.findByRole("button", { name: "Review" }));
  const dialog = await screen.findByRole("dialog", { name: "Review iCloud photos" });
  expect(within(dialog).getByText("Pictures/iCloud/a.jpg")).toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole("checkbox", { name: /b\.mp4/ }));
  await userEvent.click(within(dialog).getByRole("button", { name: "Import 1" }));
  const sent = calls.find((c) => c.path === "/api/imports/7/review" && c.method === "POST");
  expect(sent?.body).toEqual({ unticked: ["/in/b.mp4"] });
});

test("a phone's import says where its photos come from in words", async () => {
  api({ "/api/imports": [zoes] });
  render(<Imports me={owner} onChanged={() => {}} />);
  expect(await screen.findByText("Photos sent from Zoe's phone → Pictures/Zoe's phone")).toBeInTheDocument();
  expect(screen.queryByText(/phones\/1/)).toBeNull();
});

test("changing a phone's import has no step 1 and no Move photos", async () => {
  api({ "/api/imports": [zoes] });
  render(<Imports me={owner} onChanged={() => {}} />);
  await userEvent.click(await screen.findByRole("button", { name: "Edit" }));
  const dialog = await screen.findByRole("dialog");
  expect(within(dialog).getByText("Photos sent from Zoe's phone")).toBeInTheDocument();
  expect(within(dialog).queryByText(/Which folder do new photos arrive in/)).toBeNull();
  expect(within(dialog).queryByText(/Move photos instead of copying them/)).toBeNull();
  expect(within(dialog).getAllByRole("button", { name: "Choose folder…" })).toHaveLength(1);
});
