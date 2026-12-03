// SPDX-License-Identifier: AGPL-3.0-or-later
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import type { IndexStatus } from "../src/api.ts";
import { AppMenu } from "../src/timeline/AppMenu.tsx";

const idle: IndexStatus = {
  state: "idle",
  done: 0,
  total: 0,
  scanning: null,
  offline: [],
  unreadable: 0,
  message: null,
};
const win = window as unknown as { HomePixApp?: { share?: () => void; settings?: () => void } };

afterEach(() => {
  delete win.HomePixApp;
});

test("in the HomePix app, ☰ has the app's own settings (sending from this phone), which the app opens", async () => {
  win.HomePixApp = { share: vi.fn(), settings: vi.fn() };
  render(<AppMenu status={idle} owner={false} onSettings={() => {}} onPhone={() => {}} />);
  await userEvent.click(screen.getByRole("button", { name: "Menu" }));
  await userEvent.click(screen.getByRole("menuitem", { name: "Sending from this phone" }));
  expect(win.HomePixApp.settings).toHaveBeenCalled();
});

test("in a browser there's no such item", async () => {
  render(<AppMenu status={idle} owner={false} onSettings={() => {}} onPhone={() => {}} />);
  await userEvent.click(screen.getByRole("button", { name: "Menu" }));
  expect(screen.queryByRole("menuitem", { name: "Sending from this phone" })).toBeNull();
});
