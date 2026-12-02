// SPDX-License-Identifier: AGPL-3.0-or-later
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { App } from "../src/App.tsx";
import { mockApi } from "./fetch.ts";

const empty = {
  months: [],
  status: { state: "idle", done: 0, total: 0, offline: [], unreadable: 0 },
  thumbs: { format: "webp", sizes: [256, 640] },
};

afterEach(() => vi.unstubAllGlobals());

test("the bar says HomePix, without the visitor's name or device, and no phone set-up", async () => {
  mockApi({
    "/api/me": { kind: "tailnet", login: "zoe@example.com", name: "Zoë 李雷", device: "Zoë's Pixel" },
    "/api/timeline": empty,
  });
  render(<App />);
  const bar = await screen.findByRole("toolbar", { name: "HomePix" });
  expect(bar).toHaveTextContent("HomePix");
  expect(await screen.findByRole("button", { name: "Menu" })).toBeInTheDocument();
  expect(screen.queryByText(/Zoë/)).toBeNull();
  expect(screen.queryByRole("button", { name: "Use on your phone" })).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Menu" }));
  expect(screen.queryByRole("menuitem", { name: /Add folder/ })).toBeNull();
  expect(screen.queryByRole("menuitem", { name: /Use on your phone/ })).toBeNull();
});

test("the owner's bar is just HomePix, the sizes and the menu", async () => {
  mockApi({ "/api/me": { kind: "owner" }, "/api/timeline": empty });
  render(<App />);
  const bar = await screen.findByRole("toolbar", { name: "HomePix" });
  await within(bar).findByRole("button", { name: "Menu" });
  expect(within(bar).queryByRole("button", { name: "Add folder" })).toBeNull();
  expect(within(bar).queryByRole("button", { name: "Use on your phone" })).toBeNull();
  expect(within(bar).getByRole("button", { name: "Bigger tiles" })).toBeInTheDocument();
});

test("the menu has Add folder and Use on your phone for the owner", async () => {
  mockApi({
    "/api/me": { kind: "owner" },
    "/api/timeline": empty,
    "/api/phone": { state: "starting", signInUrl: null, address: null, message: null },
  });
  render(<App />);
  await userEvent.click(await screen.findByRole("button", { name: "Menu" }));
  expect(await screen.findByRole("menuitem", { name: /Add folder/ })).toBeInTheDocument();
  await userEvent.click(screen.getByRole("menuitem", { name: /Use on your phone/ }));
  expect(await screen.findByRole("heading", { name: "Use on your phone" })).toBeInTheDocument();
});

test("Add folder in the menu explains a folder it can't add", async () => {
  const fetchMock = mockApi({ "/api/me": { kind: "owner" }, "/api/timeline": empty });
  render(<App />);
  await userEvent.click(await screen.findByRole("button", { name: "Menu" }));
  fetchMock.mockImplementationOnce(async () => Response.json({ result: "overlaps", label: "Pictures" }));
  await userEvent.click(await screen.findByRole("menuitem", { name: /Add folder/ }));
  const dialog = await screen.findByRole("dialog");
  expect(within(dialog).getByText("That folder overlaps Pictures, which is already in HomePix.")).toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole("button", { name: "OK" }));
  expect(screen.queryByRole("dialog")).toBeNull();
});

test("when the server doesn't answer, the page says so in words", async () => {
  mockApi({});
  render(<App />);
  expect(await screen.findByText(/HomePix isn't answering/)).toBeInTheDocument();
});

const pictures = { id: 1, label: "Pictures", online: true, count: 1234 };
const removes = (fetchMock: ReturnType<typeof mockApi>) =>
  fetchMock.mock.calls.filter(([path]) => String(path) === "/api/libraries/1/remove").length;

test("Remove in the menu asks first, and Cancel keeps the folder", async () => {
  const fetchMock = mockApi({ "/api/me": { kind: "owner" }, "/api/timeline": empty, "/api/libraries": [pictures] });
  render(<App />);
  await userEvent.click(await screen.findByRole("button", { name: "Menu" }));
  await userEvent.click(await screen.findByRole("menuitem", { name: "Remove “Pictures”" }));
  const dialog = await screen.findByRole("dialog", { name: "Remove “Pictures”?" });
  expect(dialog).toHaveTextContent("HomePix will forget this folder and its 1,234 photos.");
  expect(dialog).toHaveTextContent("The files stay where they are");
  await userEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
  expect(screen.queryByRole("dialog")).toBeNull();
  expect(removes(fetchMock)).toBe(0);
});

test("Remove, once confirmed, removes the folder", async () => {
  const fetchMock = mockApi({
    "/api/me": { kind: "owner" },
    "/api/timeline": empty,
    "/api/libraries": [pictures],
    "/api/libraries/1/remove": { ok: true },
  });
  render(<App />);
  await userEvent.click(await screen.findByRole("button", { name: "Menu" }));
  await userEvent.click(await screen.findByRole("menuitem", { name: "Remove “Pictures”" }));
  const dialog = await screen.findByRole("dialog", { name: "Remove “Pictures”?" });
  await userEvent.click(within(dialog).getByRole("button", { name: "Remove" }));
  expect(removes(fetchMock)).toBe(1);
  await vi.waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
});

test("Remove says so when it didn't work", async () => {
  mockApi({ "/api/me": { kind: "owner" }, "/api/timeline": empty, "/api/libraries": [pictures] });
  render(<App />);
  await userEvent.click(await screen.findByRole("button", { name: "Menu" }));
  await userEvent.click(await screen.findByRole("menuitem", { name: "Remove “Pictures”" }));
  const dialog = await screen.findByRole("dialog", { name: "Remove “Pictures”?" });
  await userEvent.click(within(dialog).getByRole("button", { name: "Remove" }));
  expect(await within(dialog).findByText("HomePix couldn't remove the folder. Try again.")).toBeInTheDocument();
});
