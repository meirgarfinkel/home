// SPDX-License-Identifier: AGPL-3.0-or-later
// Settings: the library's folders (add, remove, leave a folder out, bring it back).
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import type { Me } from "../src/api.ts";
import { Settings } from "../src/settings/Settings.tsx";
import { mockApi } from "./fetch.ts";

afterEach(() => vi.unstubAllGlobals());

const owner: Me = { kind: "owner" };
const visitor: Me = { kind: "tailnet", login: "zoe@example.com", name: "Zoe", device: "pixel" };
const pictures = {
  id: 1,
  label: "Pictures",
  path: "/home/x/Pictures",
  online: true,
  count: 1234,
  leftOut: [{ path: "2015", count: 12 }],
};
const calls = (fetchMock: ReturnType<typeof mockApi>, path: string) =>
  fetchMock.mock.calls.filter(([p]) => String(p) === path);

test("the owner sees each folder with its place, count and left-out folders", async () => {
  mockApi({ "/api/libraries": [pictures] });
  render(<Settings me={owner} onChanged={() => {}} />);
  expect(await screen.findByRole("heading", { name: "Library folders" })).toBeInTheDocument();
  expect(screen.getByText("Pictures")).toBeInTheDocument();
  expect(screen.getByText("/home/x/Pictures · 1,234 photos")).toBeInTheDocument();
  expect(screen.getByText("Left out: 2015 · 12 photos")).toBeInTheDocument();
  for (const name of ["Leave out a folder…", "Remove", "Bring back", "Add folder"])
    expect(screen.getByRole("button", { name })).toBeInTheDocument();
  expect(screen.queryByText("Choose folders on the computer")).toBeNull();
});

test("a visitor sees Choose folders on the computer instead of the folder buttons", async () => {
  mockApi({ "/api/libraries": [pictures] });
  render(<Settings me={visitor} onChanged={() => {}} />);
  expect(await screen.findByText("Choose folders on the computer")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Add folder" })).toBeNull();
  expect(screen.queryByRole("button", { name: "Leave out a folder…" })).toBeNull();
  expect(screen.getByRole("button", { name: "Remove" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Bring back" })).toBeInTheDocument();
});

test("an unplugged folder says Not connected", async () => {
  mockApi({ "/api/libraries": [{ ...pictures, path: null, online: false, leftOut: [] }] });
  render(<Settings me={owner} onChanged={() => {}} />);
  expect(await screen.findByText("Not connected · 1,234 photos")).toBeInTheDocument();
});

test("Bring back sends the folder and reloads", async () => {
  const onChanged = vi.fn();
  const fetchMock = mockApi({ "/api/libraries": [pictures], "/api/libraries/1/bring-back": { ok: true } });
  render(<Settings me={owner} onChanged={onChanged} />);
  await userEvent.click(await screen.findByRole("button", { name: "Bring back" }));
  const sent = calls(fetchMock, "/api/libraries/1/bring-back");
  expect(sent).toHaveLength(1);
  const init = (sent[0] as unknown as [string, RequestInit])[1];
  expect(JSON.parse(String(init.body))).toEqual({ path: "2015" });
  await vi.waitFor(() => expect(onChanged).toHaveBeenCalled());
  expect(calls(fetchMock, "/api/libraries").length).toBeGreaterThan(1);
});

test("Leave out a folder… explains a folder outside", async () => {
  mockApi({ "/api/libraries": [pictures], "/api/libraries/1/leave-out": { result: "outside", label: "Desktop" } });
  render(<Settings me={owner} onChanged={() => {}} />);
  await userEvent.click(await screen.findByRole("button", { name: "Leave out a folder…" }));
  const dialog = await screen.findByRole("dialog");
  expect(within(dialog).getByText("Choose a folder inside Pictures.")).toBeInTheDocument();
});

test("Add folder explains a folder it can't add", async () => {
  mockApi({ "/api/libraries": [pictures], "/api/libraries/pick": { result: "overlaps", label: "Pictures" } });
  render(<Settings me={owner} onChanged={() => {}} />);
  await userEvent.click(await screen.findByRole("button", { name: "Add folder" }));
  const dialog = await screen.findByRole("dialog");
  expect(within(dialog).getByText("That folder overlaps Pictures, which is already in HomePix.")).toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole("button", { name: "OK" }));
  expect(screen.queryByRole("dialog")).toBeNull();
});

test("Remove asks first, and Cancel keeps the folder", async () => {
  const fetchMock = mockApi({ "/api/libraries": [pictures] });
  render(<Settings me={owner} onChanged={() => {}} />);
  await userEvent.click(await screen.findByRole("button", { name: "Remove" }));
  const dialog = await screen.findByRole("dialog", { name: "Remove “Pictures”?" });
  expect(dialog).toHaveTextContent("HomePix will forget this folder and its 1,234 photos.");
  expect(dialog).toHaveTextContent("The files stay where they are");
  await userEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
  expect(screen.queryByRole("dialog")).toBeNull();
  expect(calls(fetchMock, "/api/libraries/1/remove")).toHaveLength(0);
});

test("Remove, once confirmed, removes the folder", async () => {
  const onChanged = vi.fn();
  const fetchMock = mockApi({ "/api/libraries": [pictures], "/api/libraries/1/remove": { ok: true } });
  render(<Settings me={owner} onChanged={onChanged} />);
  await userEvent.click(await screen.findByRole("button", { name: "Remove" }));
  const dialog = await screen.findByRole("dialog", { name: "Remove “Pictures”?" });
  await userEvent.click(within(dialog).getByRole("button", { name: "Remove" }));
  expect(calls(fetchMock, "/api/libraries/1/remove")).toHaveLength(1);
  await vi.waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(onChanged).toHaveBeenCalled();
});

test("Remove says so when it didn't work", async () => {
  mockApi({ "/api/libraries": [pictures] });
  render(<Settings me={owner} onChanged={() => {}} />);
  await userEvent.click(await screen.findByRole("button", { name: "Remove" }));
  const dialog = await screen.findByRole("dialog", { name: "Remove “Pictures”?" });
  await userEvent.click(within(dialog).getByRole("button", { name: "Remove" }));
  expect(await within(dialog).findByText("HomePix couldn't remove the folder. Try again.")).toBeInTheDocument();
});

test("on a phone that can share: Sharing from this phone, Original quality first, Smaller kept for next time", async () => {
  mockApi({ "/api/libraries": [pictures] });
  const win = window as unknown as { HomePixApp?: { share: () => void } };
  win.HomePixApp = { share: () => {} };
  try {
    render(<Settings me={visitor} onChanged={() => {}} />);
    expect(await screen.findByRole("heading", { name: "Sharing from this phone" })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "Original quality" })).toBeChecked();
    expect(screen.getByText(/exactly as it is/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("radio", { name: "Smaller, quicker to send" }));
    expect(screen.getByText(/2,048 pixels/)).toBeInTheDocument();
    expect(localStorage.getItem("homepix.shareSize")).toBe("smaller");
  } finally {
    delete win.HomePixApp;
    localStorage.clear();
  }
});

test("where there's no Share (the computer's browser), no sharing section", async () => {
  mockApi({ "/api/libraries": [pictures] });
  render(<Settings me={owner} onChanged={() => {}} />);
  await screen.findByRole("heading", { name: "Library folders" });
  expect(screen.queryByRole("heading", { name: "Sharing from this phone" })).toBeNull();
});

test("the theme is chosen here, on a phone too, and kept for next time", async () => {
  mockApi({ "/api/libraries": [pictures] });
  render(<Settings me={visitor} onChanged={() => {}} />);
  expect(screen.getByRole("radio", { name: "System" })).toBeChecked();
  await userEvent.click(screen.getByRole("radio", { name: "Dark" }));
  expect(document.documentElement).toHaveAttribute("data-theme", "night");
  expect(localStorage.getItem("homepix-theme")).toBe("night");
  await userEvent.click(screen.getByRole("radio", { name: "System" }));
  expect(document.documentElement).not.toHaveAttribute("data-theme");
});

test("Auto start on the computer: shown as it is, and turned on from here", async () => {
  const fetchMock = mockApi({
    "/api/libraries": [pictures],
    "/api/start-with-computer": (init?: RequestInit) => ({ on: init?.method === "PUT" }),
  });
  render(<Settings me={owner} onChanged={() => {}} />);
  const auto = await screen.findByRole("switch", { name: "Start HomePix when you log in to this computer" });
  expect(auto).not.toBeChecked();
  await userEvent.click(auto);
  await vi.waitFor(() => expect(auto).toBeChecked());
  const put = (calls(fetchMock, "/api/start-with-computer") as unknown as [string, RequestInit][]).at(-1);
  expect(JSON.parse(String(put?.[1].body))).toEqual({ on: true });
});

test("a phone has no Auto start", async () => {
  const fetchMock = mockApi({ "/api/libraries": [pictures], "/api/start-with-computer": { on: true } });
  render(<Settings me={visitor} onChanged={() => {}} />);
  await screen.findByText("Pictures");
  expect(screen.queryByRole("heading", { name: "Auto start" })).toBeNull();
  expect(calls(fetchMock, "/api/start-with-computer")).toHaveLength(0);
});

test("with no folder window (a computer with no screen), Add folder asks for the folder's path", async () => {
  const onChanged = vi.fn();
  const fetchMock = mockApi({
    "/api/libraries": [pictures],
    "/api/libraries/pick": (init?: RequestInit) => {
      const typed = init?.body ? (JSON.parse(String(init.body)) as { path: string }).path : null;
      if (typed === null)
        return { result: "unavailable", message: "This computer has no screen to show a folder window on." };
      if (typed === "Photos")
        return { result: "not-a-folder", message: "Type the folder's whole path, starting with /." };
      return { result: "added", label: "Photos" };
    },
  });
  render(<Settings me={owner} onChanged={onChanged} />);
  await userEvent.click(await screen.findByRole("button", { name: "Add folder" }));
  const dialog = await screen.findByRole("dialog", { name: "Add folder" });
  expect(
    within(dialog).getByText(
      "This computer has no screen to show a folder window on. Type the folder's path on it instead.",
    ),
  ).toBeInTheDocument();
  const field = within(dialog).getByRole("textbox", { name: "Folder" });
  await userEvent.type(field, "Photos");
  await userEvent.click(within(dialog).getByRole("button", { name: "Choose" }));
  expect(await within(dialog).findByText("Type the folder's whole path, starting with /.")).toBeInTheDocument();
  await userEvent.clear(field);
  await userEvent.type(field, "/mnt/ssd/Photos{Enter}");
  await vi.waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  const sent = calls(fetchMock, "/api/libraries/pick").map(
    ([, init]) => (init as RequestInit | undefined)?.body ?? null,
  );
  expect(sent).toEqual([null, JSON.stringify({ path: "Photos" }), JSON.stringify({ path: "/mnt/ssd/Photos" })]);
  expect(onChanged).toHaveBeenCalled();
});
