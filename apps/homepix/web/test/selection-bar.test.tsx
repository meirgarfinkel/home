// SPDX-License-Identifier: AGPL-3.0-or-later
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";

const api = vi.hoisted(() => ({
  deleteItems: vi.fn(),
  getItem: vi.fn(),
  rotateItem: vi.fn(),
}));
vi.mock("../src/api.ts", () => api);
const share = vi.hoisted(() => ({ canShareMany: vi.fn(() => false), shareMany: vi.fn(async () => null) }));
vi.mock("../src/viewer/share.ts", () => share);

import { SelectionBar } from "../src/timeline/SelectionBar.tsx";
import type { Picked } from "../src/timeline/selection.tsx";

const some = (n: number): Picked =>
  new Map(Array.from({ length: n }, (_, i) => [i + 1, { fingerprint: `f${i + 1}`, month: "2026-03" }]));

function setup(n: number) {
  const onClear = vi.fn();
  const changed = vi.fn((done: Promise<unknown>) => done.catch(() => {}));
  render(<SelectionBar picked={some(n)} onClear={onClear} changed={changed} onSaid={() => {}} />);
  return { onClear, changed };
}

beforeEach(() => {
  api.deleteItems.mockReset().mockResolvedValue({ ok: true, done: true, unplugged: 0 });
  api.getItem.mockReset().mockResolvedValue({ id: 1, kind: "photo", canRotate: true });
  share.canShareMany.mockReturnValue(false);
});

test("the count in words, and ✕ clears", async () => {
  const { onClear } = setup(3);
  expect(screen.getByText("3 selected")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Clear selection" }));
  expect(onClear).toHaveBeenCalled();
});

test("Rotate only when exactly one is selected (and it can be turned)", async () => {
  setup(1);
  expect(await screen.findByRole("button", { name: "Rotate" })).toBeInTheDocument();
});

test("no Rotate for two", () => {
  setup(2);
  expect(screen.queryByRole("button", { name: "Rotate" })).toBeNull();
});

test("Delete sends them all as one, then the selection goes", async () => {
  const { onClear, changed } = setup(3);
  await userEvent.click(screen.getByRole("button", { name: "Delete" }));
  expect(api.deleteItems).toHaveBeenCalledWith({ ids: [1, 2, 3], fingerprints: ["f1", "f2", "f3"] });
  expect(changed).toHaveBeenCalled();
  await vi.waitFor(() => expect(onClear).toHaveBeenCalled());
});

test("Delete of more than 20 asks first", async () => {
  setup(21);
  await userEvent.click(screen.getByRole("button", { name: "Delete" }));
  expect(api.deleteItems).not.toHaveBeenCalled();
  expect(screen.getByRole("dialog", { name: "Move 21 photos to the Trash?" })).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Move to Trash" }));
  expect(api.deleteItems).toHaveBeenCalled();
});

test("Share only where Share is; more than 100 says the limit", async () => {
  setup(2);
  expect(screen.queryByRole("button", { name: "Share" })).toBeNull();
});

test("Share of 101 says Share up to 100 photos at a time", async () => {
  share.canShareMany.mockReturnValue(true);
  setup(101);
  await userEvent.click(screen.getByRole("button", { name: "Share" }));
  expect(share.shareMany).not.toHaveBeenCalled();
  expect(screen.getByText("Share up to 100 photos at a time")).toBeInTheDocument();
});

test("Download is there", () => {
  setup(2);
  expect(screen.getByRole("button", { name: "Download" })).toBeInTheDocument();
});
