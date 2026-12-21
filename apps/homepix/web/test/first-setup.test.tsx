// SPDX-License-Identifier: AGPL-3.0-or-later
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { App } from "../src/App.tsx";
import { YourPhotos } from "../src/setup/YourPhotos.tsx";
import { mockApi } from "./fetch.ts";

const empty = {
  months: [],
  status: { state: "idle", done: 0, total: 0, offline: [], unreadable: 0 },
  thumbs: { format: "webp", sizes: [256, 640] },
};
const folder = { id: 1, label: "Photos", path: "/home/ann/Photos", online: true, count: 0, leftOut: [] };

afterEach(() => vi.unstubAllGlobals());

test("a fresh install opens into the setup on the computer", async () => {
  mockApi({ "/api/me": { kind: "owner" }, "/api/setup": { finished: false }, "/api/timeline": empty });
  render(<App />);
  expect(await screen.findByText("Step 1 of 3")).toBeVisible();
  expect(screen.queryByRole("toolbar", { name: "HomePix" })).toBeNull();
});

test("a tailnet visitor never sees the setup", async () => {
  mockApi({
    "/api/me": { kind: "tailnet", login: "ann@example.com", name: "Ann Lee", device: "Pixel" },
    "/api/setup": { finished: false },
    "/api/timeline": empty,
  });
  render(<App />);
  expect(await screen.findByRole("toolbar", { name: "HomePix" })).toBeInTheDocument();
  expect(screen.queryByText("Step 1 of 3")).toBeNull();
});

test("once finished, the app shows", async () => {
  mockApi({ "/api/me": { kind: "owner" }, "/api/setup": { finished: true }, "/api/timeline": empty });
  render(<App />);
  expect(await screen.findByRole("toolbar", { name: "HomePix" })).toBeInTheDocument();
});

test("Your photos: Finish waits for a folder", async () => {
  mockApi({ "/api/libraries": [] });
  render(<YourPhotos finish={vi.fn()} />);
  expect(await screen.findByRole("button", { name: "Finish" })).toBeDisabled();
  expect(screen.getByText("Add a folder to finish.")).toBeVisible();
});

test("Your photos: a folder added lists it, and Finish finishes", async () => {
  let libraries: unknown[] = [];
  mockApi({
    "/api/libraries": () => libraries,
    "/api/libraries/pick": () => {
      libraries = [folder];
      return { result: "added", label: "Photos" };
    },
  });
  const finish = vi.fn().mockResolvedValue(undefined);
  render(<YourPhotos finish={finish} />);
  await userEvent.click(await screen.findByRole("button", { name: "Add folder" }));
  expect(await screen.findByText("/home/ann/Photos")).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Finish" }));
  expect(finish).toHaveBeenCalled();
});

test("Your photos: with no folder window, the path is typed", async () => {
  mockApi({
    "/api/libraries": [],
    "/api/libraries/pick": (init?: RequestInit) =>
      init?.body ? { result: "added", label: "Photos" } : { result: "unavailable", message: "No screen here." },
  });
  render(<YourPhotos finish={vi.fn()} />);
  await userEvent.click(await screen.findByRole("button", { name: "Add folder" }));
  expect(await screen.findByText("No screen here. Type the folder's path on it instead.")).toBeVisible();
});
