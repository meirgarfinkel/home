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

test("the bar shows the HomePix logo, without the visitor's name or device, and no phone set-up", async () => {
  mockApi({
    "/api/me": { kind: "tailnet", login: "zoe@example.com", name: "Zoë 李雷", device: "Zoë's Pixel" },
    "/api/timeline": empty,
  });
  render(<App />);
  const bar = await screen.findByRole("toolbar", { name: "HomePix" });
  expect(within(bar).getByRole("img", { name: "HomePix" })).toBeInTheDocument();
  expect(await screen.findByRole("button", { name: "Menu" })).toBeInTheDocument();
  expect(screen.queryByText(/Zoë/)).toBeNull();
  expect(screen.queryByRole("button", { name: "Use on your phone" })).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Menu" }));
  expect(screen.queryByRole("menuitem", { name: /Add folder/ })).toBeNull();
  expect(screen.queryByRole("menuitem", { name: /Use on your phone/ })).toBeNull();
  expect(screen.getByRole("menuitem", { name: "Settings" })).toBeInTheDocument();
});

test("Settings in the menu opens the Settings page, and Back returns", async () => {
  mockApi({ "/api/me": { kind: "owner" }, "/api/timeline": empty, "/api/libraries": [] });
  render(<App />);
  await userEvent.click(await screen.findByRole("button", { name: "Menu" }));
  await userEvent.click(await screen.findByRole("menuitem", { name: "Settings" }));
  expect(await screen.findByRole("heading", { name: "Settings" })).toBeInTheDocument();
  expect(window.location.pathname).toBe("/settings");
  await userEvent.click(screen.getByRole("button", { name: "HomePix" })); // the logo: home
  expect(screen.queryByRole("heading", { name: "Settings" })).toBeNull();
});

test("a page of its own has the logo (home), its title and the menu in the bar, and no second heading", async () => {
  mockApi({
    "/api/me": { kind: "owner" },
    "/api/timeline": empty,
    "/api/libraries": [],
    "/api/phone": { state: "starting", signInUrl: null, address: null, message: null },
  });
  render(<App />);
  for (const title of ["Settings", "Use on your phone"]) {
    await userEvent.click(await screen.findByRole("button", { name: "Menu" }));
    await userEvent.click(await screen.findByRole("menuitem", { name: new RegExp(`^${title}`) }));
    const bar = await screen.findByRole("toolbar");
    expect(within(bar).getByRole("heading", { level: 1, name: title })).toBeInTheDocument();
    const home = within(bar).getByRole("button", { name: "HomePix" });
    expect(home.querySelector("img")?.getAttribute("src")).toMatch(/homepix-icon/); // the old homepix's logo, as it is
    expect(within(bar).queryByRole("button", { name: "Back" })).toBeNull();
    expect(within(bar).queryByText("HomePix")).toBeNull(); // (the logo alone, named for screen readers)
    expect(screen.getAllByRole("heading", { name: title })).toHaveLength(1);
    await userEvent.click(within(bar).getByRole("button", { name: "HomePix" }));
    expect(window.location.pathname).toBe("/");
  }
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

test("the library's bar shows the logo instead of the word HomePix", async () => {
  mockApi({ "/api/me": { kind: "owner" }, "/api/timeline": empty });
  render(<App />);
  const bar = await screen.findByRole("toolbar", { name: "HomePix" });
  expect(within(bar).getByRole("img", { name: "HomePix" }).getAttribute("src")).toMatch(/homepix-icon/);
  expect(within(bar).queryByText("HomePix")).toBeNull();
});

test("the menu has Settings for everyone and Use on your phone for the owner", async () => {
  mockApi({
    "/api/me": { kind: "owner" },
    "/api/timeline": empty,
    "/api/phone": { state: "starting", signInUrl: null, address: null, message: null },
  });
  render(<App />);
  await userEvent.click(await screen.findByRole("button", { name: "Menu" }));
  expect(await screen.findByRole("menuitem", { name: "Settings" })).toBeInTheDocument();
  expect(screen.queryByRole("menuitem", { name: /Add folder/ })).toBeNull();
  await userEvent.click(screen.getByRole("menuitem", { name: /Use on your phone/ }));
  expect(await screen.findByRole("heading", { name: "Use on your phone" })).toBeInTheDocument();
});

test("when the server doesn't answer, the page says so in words", async () => {
  mockApi({});
  render(<App />);
  expect(await screen.findByText(/HomePix isn't answering/)).toBeInTheDocument();
});
