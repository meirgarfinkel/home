// SPDX-License-Identifier: AGPL-3.0-or-later
import { render, screen } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "../src/App.tsx";
import { mockApi } from "./fetch.ts";

const empty = {
  months: [],
  status: { state: "idle", done: 0, total: 0, offline: [], unreadable: 0 },
  thumbs: { format: "webp", sizes: [256, 640] },
};

afterEach(() => vi.unstubAllGlobals());

test("a tailnet visitor sees their name and device in the bar, and no phone set-up", async () => {
  mockApi({
    "/api/me": { kind: "tailnet", login: "zoe@example.com", name: "Zoë 李雷", device: "Zoë's Pixel" },
    "/api/timeline": empty,
  });
  render(<App />);
  expect(await screen.findByText("Zoë 李雷 · Zoë's Pixel")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Use on your phone" })).toBeNull();
});

test("the owner sees Use on your phone and the size buttons", async () => {
  mockApi({ "/api/me": { kind: "owner" }, "/api/timeline": empty });
  render(<App />);
  expect(await screen.findByRole("button", { name: "Use on your phone" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Bigger tiles" })).toBeInTheDocument();
});

test("when the server doesn't answer, the page says so in words", async () => {
  mockApi({});
  render(<App />);
  expect(await screen.findByText(/homepix isn't answering/)).toBeInTheDocument();
});
