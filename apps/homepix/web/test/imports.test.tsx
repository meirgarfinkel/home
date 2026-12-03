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
  for (const name of ["Edit", "Pause", "Check now", "New import automation"])
    expect(screen.getByRole("button", { name })).toBeInTheDocument();
});

test("a phone sees Set up imports on the computer, and no Edit or New import automation", async () => {
  api({ "/api/imports": [{ ...inbox, paused: true }] });
  render(<Imports me={visitor} onChanged={() => {}} />);
  expect(await screen.findByText("Set up imports on the computer")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Edit" })).toBeNull();
  expect(screen.queryByRole("button", { name: "New import automation" })).toBeNull();
  expect(screen.getByRole("button", { name: "Resume" })).toBeInTheDocument();
});

test("Pause sends paused and reloads", async () => {
  const calls = api({ "/api/imports": [inbox], "/api/imports/7/pause": { ok: true } });
  render(<Imports me={visitor} onChanged={() => {}} />);
  await userEvent.click(await screen.findByRole("button", { name: "Pause" }));
  expect(calls.find((c) => c.path === "/api/imports/7/pause")?.body).toEqual({ paused: true });
});

const SUGGEST = "/api/imports/suggest";
const icloud = { label: "iCloud Photos", path: "/home/x/Pictures/iCloud Photos/Photos" };
const pictures = { id: 1, label: "Pictures", path: "/home/x/Pictures" };
const suggestions = (found = [icloud], libraries = [pictures]) => ({
  found,
  newFolder: "",
  newFolderIn: "/home/x/HomePix imports",
  libraries,
});

async function openNew() {
  await userEvent.click(await screen.findByRole("button", { name: "New import automation" }));
  const dialog = await screen.findByRole("dialog", { name: "New import automation" });
  await userEvent.click(within(dialog).getByRole("button", { name: /A folder on this computer/ }));
  return dialog;
}

test("a new import automation asks first where new photos come from", async () => {
  api({ "/api/imports": [], [SUGGEST]: suggestions() });
  render(<Imports me={owner} onChanged={() => {}} />);
  await userEvent.click(await screen.findByRole("button", { name: "New import automation" }));
  const dialog = await screen.findByRole("dialog", { name: "New import automation" });
  expect(within(dialog).getByText("Where do new photos come from?")).toBeInTheDocument();
  expect(within(dialog).getByRole("button", { name: /A phone/ })).toBeInTheDocument();
  expect(within(dialog).queryByRole("textbox", { name: "1. Name" })).toBeNull();
  await userEvent.click(within(dialog).getByRole("button", { name: /A folder on this computer/ }));
  expect(within(dialog).getByRole("textbox", { name: "1. Name" })).toBeInTheDocument();
});

test("A phone goes to Use on your phone", async () => {
  api({ "/api/imports": [], [SUGGEST]: suggestions() });
  const moved = vi.fn();
  window.addEventListener("popstate", moved);
  try {
    render(<Imports me={owner} onChanged={() => {}} />);
    await userEvent.click(await screen.findByRole("button", { name: "New import automation" }));
    const dialog = await screen.findByRole("dialog", { name: "New import automation" });
    await userEvent.click(within(dialog).getByRole("button", { name: /A phone/ }));
    expect(window.location.pathname).toBe("/phone");
    expect(moved).toHaveBeenCalled();
    await vi.waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  } finally {
    window.removeEventListener("popstate", moved);
    window.history.pushState(null, "", "/");
  }
});

const sent = (calls: { path: string; method: string; body: unknown }[]) =>
  calls.find((c) => c.path === "/api/imports" && c.method === "POST")?.body;

test("a new import automation asks the name first, then offers what it found, chosen already", async () => {
  const calls = api({ "/api/imports": [], [SUGGEST]: suggestions(), "POST /api/imports": { ok: true, id: 1 } });
  render(<Imports me={owner} onChanged={() => {}} />);
  const dialog = await openNew();
  const text = dialog.textContent ?? "";
  const steps = ["1. Name", "2. Which folder do new photos arrive in?", "3. Where should they go?"];
  expect(steps.map((s) => text.indexOf(s)).every((at, k, all) => at >= 0 && (k === 0 || at > (all[k - 1] ?? 0)))).toBe(
    true,
  );
  expect(await within(dialog).findByRole("radio", { name: /iCloud Photos/ })).toBeChecked();
  expect(within(dialog).getByRole("switch", { name: /Move photos instead of copying them/ })).not.toBeChecked();
  await userEvent.type(within(dialog).getByRole("textbox", { name: "1. Name" }), "Meir's iCloud");
  expect(within(dialog).getByRole("radio", { name: "Into a new folder: Pictures/Meir's iCloud" })).toBeChecked();
  await userEvent.click(within(dialog).getByRole("button", { name: "Start importing" }));
  expect(sent(calls)).toEqual({
    name: "Meir's iCloud",
    comesFrom: icloud.path,
    newFolder: false,
    goesInto: null,
    intoLibrary: 1,
    tidy: false,
    emptyAfter: false,
    askFirst: false,
    confirmLeaveOut: false,
  });
});

test("with nothing found, a new folder named after it is offered, and photos are moved out of it", async () => {
  const calls = api({ "/api/imports": [], [SUGGEST]: suggestions([]), "POST /api/imports": { ok: true, id: 1 } });
  render(<Imports me={owner} onChanged={() => {}} />);
  const dialog = await openNew();
  await userEvent.type(within(dialog).getByRole("textbox", { name: "1. Name" }), "Scans");
  expect(
    await within(dialog).findByRole("radio", { name: /A new folder: \/home\/x\/HomePix imports\/Scans/ }),
  ).toBeChecked();
  expect(within(dialog).getByRole("switch", { name: /Move photos instead of copying them/ })).toBeChecked();
  await userEvent.click(within(dialog).getByRole("button", { name: "Start importing" }));
  expect(sent(calls)).toMatchObject({ comesFrom: null, newFolder: true, emptyAfter: true });
});

test("renamed by date needs no folder: it goes into the library's year folders", async () => {
  const calls = api({ "/api/imports": [], [SUGGEST]: suggestions(), "POST /api/imports": { ok: true, id: 1 } });
  render(<Imports me={owner} onChanged={() => {}} />);
  const dialog = await openNew();
  await userEvent.type(within(dialog).getByRole("textbox", { name: "1. Name" }), "Phone backup");
  await userEvent.click(await within(dialog).findByRole("radio", { name: /Renamed by date, into year folders/ }));
  await userEvent.click(within(dialog).getByRole("button", { name: "Start importing" }));
  expect(sent(calls)).toMatchObject({ goesInto: null, intoLibrary: 1, tidy: true });
});

test("another folder can still be chosen for each step", async () => {
  const calls = api({
    "/api/imports": [],
    [SUGGEST]: suggestions(),
    "POST /api/imports/pick-from": { result: "chosen", path: "/home/x/Inbox" },
    "POST /api/imports/pick-into": { result: "chosen", path: "/home/x/Pictures/Inbox" },
    "POST /api/imports": { ok: true, id: 1 },
  });
  render(<Imports me={owner} onChanged={() => {}} />);
  const dialog = await openNew();
  await within(dialog).findByRole("radio", { name: /iCloud Photos/ });
  const [from, into] = within(dialog).getAllByRole("button", { name: "Choose another folder…" });
  await userEvent.click(from!);
  expect(await within(dialog).findByRole("radio", { name: "/home/x/Inbox" })).toBeChecked();
  expect(within(dialog).getByRole("textbox", { name: "1. Name" })).toHaveValue("Inbox"); // (from the folder)
  await userEvent.click(into!);
  expect(await within(dialog).findByRole("radio", { name: "/home/x/Pictures/Inbox" })).toBeChecked();
  await userEvent.click(within(dialog).getByRole("button", { name: "Start importing" }));
  expect(sent(calls)).toMatchObject({ comesFrom: "/home/x/Inbox", goesInto: "/home/x/Pictures/Inbox", tidy: false });
  await vi.waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
});

test("with more than one library, which one is asked; with one it isn't", async () => {
  const two = [pictures, { id: 2, label: "Old photos", path: "/mnt/old" }];
  api({ "/api/imports": [], [SUGGEST]: suggestions([icloud], two) });
  render(<Imports me={owner} onChanged={() => {}} />);
  const dialog = await openNew();
  expect(await within(dialog).findByRole("radio", { name: "Old photos" })).toBeInTheDocument();
  expect(within(dialog).getByRole("radio", { name: "Pictures" })).toBeChecked();
});

test("the move warning looks like a warning, apart from the switch's words", async () => {
  api({ "/api/imports": [], [SUGGEST]: suggestions() });
  render(<Imports me={owner} onChanged={() => {}} />);
  const dialog = await openNew();
  const warning = await within(dialog).findByText(
    "Not for iCloud or other syncing folders: it deletes them there too.",
  );
  expect(warning.closest(".hp-form-warning")).not.toBeNull();
});

test("a problem is shown in the form", async () => {
  api({ "/api/imports": [inbox], "PUT /api/imports/7": { problem: '"Phone" already imports from that folder.' } });
  render(<Imports me={owner} onChanged={() => {}} />);
  await userEvent.click(await screen.findByRole("button", { name: "Edit" }));
  const dialog = await screen.findByRole("dialog", { name: "Change import automation" });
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
  const dialog = await screen.findByRole("dialog", { name: "Change import automation" });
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
  expect(within(dialog).getAllByRole("button", { name: "Choose another folder…" })).toHaveLength(1);
});

test("renamed by date greys out choosing another folder for where they go", async () => {
  api({ "/api/imports": [], [SUGGEST]: suggestions() });
  render(<Imports me={owner} onChanged={() => {}} />);
  const dialog = await openNew();
  await userEvent.click(await within(dialog).findByRole("radio", { name: /Renamed by date, into year folders/ }));
  const [from, into] = within(dialog).getAllByRole("button", { name: "Choose another folder…" });
  expect(into).toBeDisabled();
  expect(from).not.toBeDisabled();
  await userEvent.click(within(dialog).getByRole("radio", { name: /Into a new folder/ }));
  expect(into).not.toBeDisabled();
});
