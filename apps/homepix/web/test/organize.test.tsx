// SPDX-License-Identifier: AGPL-3.0-or-later
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";

const api = vi.hoisted(() => ({
  previewOrganize: vi.fn(),
  organizeLibrary: vi.fn(),
}));
vi.mock("../src/api.ts", () => api);

import { OrganizeDialog } from "../src/timeline/OrganizeDialog.tsx";

test("Organize library: the preview in plain words, then Organize N files", async () => {
  api.previewOrganize.mockResolvedValue({
    files: 3,
    renamed: 1,
    moved: 1,
    unsorted: 1,
    examples: [{ from: "2022/IMG_1.jpg", to: "2022/2022_04_01_07_32_31.jpg" }],
  });
  api.organizeLibrary.mockResolvedValue({ ok: true, done: true });
  const changed = vi.fn();
  const onClose = vi.fn();
  render(<OrganizeDialog isOpen onClose={onClose} changed={changed} />);
  expect(await screen.findByText("1 renamed in its year folder")).toBeInTheDocument();
  expect(screen.getByText("1 moved to its year folder")).toBeInTheDocument();
  expect(screen.getByText("1 with no date moved to Unsorted")).toBeInTheDocument();
  expect(screen.getByText("2022/IMG_1.jpg → 2022/2022_04_01_07_32_31.jpg")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Organize 3 files" }));
  expect(api.organizeLibrary).toHaveBeenCalled();
  expect(changed).toHaveBeenCalled();
  await vi.waitFor(() => expect(onClose).toHaveBeenCalled());
});

test("nothing to do says so, and there's nothing to press", async () => {
  api.previewOrganize.mockResolvedValue({ files: 0, renamed: 0, moved: 0, unsorted: 0, examples: [] });
  render(<OrganizeDialog isOpen onClose={() => {}} changed={() => {}} />);
  expect(await screen.findByText("Everything is already organized.")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /^Organize/ })).toBeNull();
});

test("photos still being added are said to be left for next time", async () => {
  api.previewOrganize.mockResolvedValue({ files: 0, renamed: 0, moved: 0, unsorted: 0, examples: [], reading: 18 });
  render(<OrganizeDialog isOpen onClose={() => {}} changed={() => {}} />);
  expect(
    await screen.findByText("HomePix is still adding 18 photos: they're left as they are until next time."),
  ).toBeInTheDocument();
});
