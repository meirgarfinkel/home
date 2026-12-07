// SPDX-License-Identifier: AGPL-3.0-or-later
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import type { DupGroup, Duplicates, DupPreview } from "../src/api.ts";
import { DuplicatesPage } from "../src/duplicates/DuplicatesPage.tsx";
import { mockApi } from "./fetch.ts";

const thumbs = { format: "webp", sizes: [256, 640] };
const copy = (id: number, path: string, w = 4032, h = 3024, size = 3_200_000) => ({
  id,
  fingerprint: `fp${id}`,
  kind: "photo",
  width: w,
  height: h,
  size,
  path,
  taken: "2024-06-01T09:00:00",
});
const near: DupGroup = {
  key: "g1",
  how: "near",
  skipped: false,
  keep: 1,
  copies: [copy(1, "2024/IMG_1.jpg"), copy(2, "2024/small/IMG_1.jpg", 1024, 768, 400_000)],
};
const exact: DupGroup = {
  key: "g2",
  how: "exact",
  skipped: false,
  keep: 3,
  copies: [copy(3, "2023/IMG_5.jpg"), copy(4, "2023/IMG_5 copy.jpg"), copy(5, "Old/IMG_5.jpg")],
};
const list = (groups: DupGroup[], unchecked = 0): Duplicates => {
  const shown = groups.filter((g) => !g.skipped);
  return {
    groups,
    count: {
      groups: shown.length,
      extras: shown.reduce((n, g) => n + g.copies.length - 1, 0),
      skipped: groups.length - shown.length,
    },
    unchecked,
  };
};
const preview: DupPreview = {
  groups: 2,
  files: 3,
  details: [{ keeper: "2024/IMG_1.jpg", text: "Date and location from IMG_1.jpg" }],
  renamed: [{ from: "2023/2023_01_01_00_00_00.jpg", to: "2024/2024_09_01_12_00_00.jpg" }],
  exiftool: true,
  token: "t1",
};

/** The JSON sent with the page's last request to path. */
function sent(fetch: ReturnType<typeof mockApi>, path: string): unknown {
  const calls = fetch.mock.calls.filter((c) => String(c[0]) === path) as unknown as [string, RequestInit][];
  const call = calls.at(-1);
  return call ? JSON.parse(String(call[1].body ?? "null")) : undefined;
}
const asked = (fetch: ReturnType<typeof mockApi>, path: string) =>
  fetch.mock.calls.filter((c) => String(c[0]) === path).length;

function show(routes: Record<string, unknown>, onOpen = vi.fn()) {
  const fetch = mockApi(routes);
  let version = 0;
  const changed = vi.fn(async (done: Promise<unknown>) => {
    await done.catch(() => {});
    version += 1;
    view.rerender(<DuplicatesPage version={version} thumbs={thumbs} changed={changed} onOpen={onOpen} />);
  });
  const view = render(<DuplicatesPage version={version} thumbs={thumbs} changed={changed} onOpen={onOpen} />);
  return { fetch, changed, onOpen, view };
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

test("shows the head counts and the keep line", async () => {
  show({ "/api/duplicates": list([near, { ...exact, skipped: true }]) });
  expect(await screen.findByText("1 group, 1 extra copy, 1 skipped")).toBeTruthy();
  expect(screen.getByText("The marked copy is kept. Tap another to keep it instead.")).toBeTruthy();
  expect(screen.getByText("Looks the same")).toBeTruthy();
  expect(screen.getByText("4,032 × 3,024 · 3.2 MB · 2024/IMG_1.jpg")).toBeTruthy();
  expect(screen.getAllByText("Keep")).toHaveLength(2);
  expect(screen.getAllByText("Extra")).toHaveLength(3);
});

test('shows "Still checking N photos." while unchecked', async () => {
  show({ "/api/duplicates": list([near], 1234) });
  expect(await screen.findByText("Still checking 1,234 photos.")).toBeTruthy();
});

test("a tap keeps that copy", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  let keep = 1;
  const { fetch } = show({
    "/api/duplicates": () => list([{ ...near, keep }]),
    "/api/duplicates/keep": (init?: RequestInit) => {
      keep = (JSON.parse(String(init?.body)) as { item: number }).item;
      return { ok: true };
    },
  });
  const extra = await screen.findByRole("button", { name: /2024\/small\/IMG_1\.jpg/ });
  expect(extra.getAttribute("aria-pressed")).toBe("false");
  fireEvent.click(extra);
  await act(() => vi.advanceTimersByTimeAsync(400));
  await waitFor(() => expect(sent(fetch, "/api/duplicates/keep")).toEqual({ key: "g1", item: 2 }));
  await waitFor(() =>
    expect(screen.getByRole("button", { name: /2024\/small\/IMG_1\.jpg/ }).getAttribute("aria-pressed")).toBe("true"),
  );
});

test("double click opens the copy", async () => {
  const { fetch, onOpen } = show({ "/api/duplicates": list([near]) });
  const extra = await screen.findByRole("button", { name: /2024\/small\/IMG_1\.jpg/ });
  fireEvent.click(extra);
  fireEvent.click(extra);
  fireEvent.doubleClick(extra);
  expect(onOpen).toHaveBeenCalledWith(near.copies[1], "g1");
  await new Promise((r) => setTimeout(r, 400));
  expect(asked(fetch, "/api/duplicates/keep")).toBe(0); // (a double click doesn't also keep)
});

test("Skip for now moves the group under Skipped for now and Decide now brings it back", async () => {
  let skipped = false;
  const { fetch } = show({
    "/api/duplicates": () => list([{ ...near, skipped }, exact]),
    "/api/duplicates/skip": (init?: RequestInit) => {
      skipped = (JSON.parse(String(init?.body)) as { skipped: boolean }).skipped;
      return { ok: true };
    },
  });
  const first = (await screen.findAllByRole("group"))[0]!;
  await userEvent.click(within(first).getByRole("button", { name: "Skip for now" }));
  expect(sent(fetch, "/api/duplicates/skip")).toEqual({ key: "g1", skipped: true });
  const later = await screen.findByRole("region", { name: "Skipped for now" });
  await userEvent.click(within(later).getByRole("button", { name: "Decide now" }));
  expect(sent(fetch, "/api/duplicates/skip")).toEqual({ key: "g1", skipped: false });
  await waitFor(() => expect(screen.queryByRole("region", { name: "Skipped for now" })).toBeNull());
});

test("Not duplicates calls notDuplicates and refreshes", async () => {
  let apart = false;
  const { fetch, changed } = show({
    "/api/duplicates": () => list(apart ? [exact] : [near, exact]),
    "/api/duplicates/apart": () => {
      apart = true;
      return { ok: true, done: true };
    },
  });
  const first = (await screen.findAllByRole("group"))[0]!;
  await userEvent.click(within(first).getByRole("button", { name: "Not duplicates" }));
  expect(sent(fetch, "/api/duplicates/apart")).toEqual({ keys: ["g1"] });
  expect(changed).toHaveBeenCalled();
  await waitFor(() => expect(screen.getAllByRole("group")).toHaveLength(1));
});

test("Move all is its own size, at the right end of the bar", async () => {
  show({ "/api/duplicates": list([near, exact]) });
  const move = await screen.findByRole("button", { name: "Move all 3 extras to Trash…" });
  expect(move.closest(".hp-dock")).toHaveClass("hp-dock-end");
});

test("Move all opens the preview with its lines and buttons", async () => {
  show({ "/api/duplicates": list([near, exact]), "/api/duplicates/preview": preview });
  await userEvent.click(await screen.findByRole("button", { name: "Move all 3 extras to Trash…" }));
  const dialog = await screen.findByRole("dialog");
  expect(within(dialog).getByText("3 files will move to the Trash, from 2 groups of duplicates.")).toBeTruthy();
  expect(within(dialog).getByText("Each group keeps its marked copy. 1 kept photo takes details:")).toBeTruthy();
  expect(within(dialog).getByText("2024/IMG_1.jpg: Date and location from IMG_1.jpg")).toBeTruthy();
  expect(within(dialog).getByText("2023/2023_01_01_00_00_00.jpg is renamed 2024/2024_09_01_12_00_00.jpg")).toBeTruthy();
  expect(within(dialog).getByRole("button", { name: "Cancel" })).toBeTruthy();
  expect(within(dialog).getByRole("button", { name: "Move 3 files to Trash" })).toBeTruthy();
});

test("the ExifTool line shows when exiftool is false", async () => {
  show({
    "/api/duplicates": list([near]),
    "/api/duplicates/preview": { ...preview, exiftool: false, details: [], renamed: [] },
  });
  await userEvent.click(await screen.findByRole("button", { name: /^Move all/ }));
  const dialog = await screen.findByRole("dialog");
  expect(
    within(dialog).getByText("ExifTool isn't installed, so no details are copied into the kept photos."),
  ).toBeTruthy();
});

test("confirming trashes and the page asks again", async () => {
  let gone = false;
  const { fetch, changed } = show({
    "/api/duplicates": () => list(gone ? [] : [near, exact]),
    "/api/duplicates/preview": preview,
    "/api/duplicates/trash": () => {
      gone = true;
      return { ok: true, done: true };
    },
  });
  await userEvent.click(await screen.findByRole("button", { name: /^Move all/ }));
  await userEvent.click(await screen.findByRole("button", { name: "Move 3 files to Trash" }));
  expect(sent(fetch, "/api/duplicates/trash")).toEqual({ token: "t1" });
  expect(changed).toHaveBeenCalled();
  expect(await screen.findByText("No duplicates.")).toBeTruthy();
  expect(screen.queryByRole("dialog")).toBeNull();
});

test("a kept photo that couldn't take its details is said on the page", async () => {
  show({
    "/api/duplicates": list([near, exact]),
    "/api/duplicates/preview": preview,
    "/api/duplicates/trash": { ok: true, done: true, skipped: [{ path: "2024/IMG_1.jpg", why: "permission denied" }] },
  });
  await userEvent.click(await screen.findByRole("button", { name: /^Move all/ }));
  await userEvent.click(await screen.findByRole("button", { name: "Move 3 files to Trash" }));
  expect(await screen.findByText("2024/IMG_1.jpg was left as it was: permission denied")).toBeTruthy();
  expect(screen.getByText("Undo in the menu puts everything back.")).toBeTruthy();
});

test("a stale preview shows the message and the new preview", async () => {
  const fresh = { ...preview, files: 2, token: "t2", details: [], renamed: [] };
  const { fetch } = show({
    "/api/duplicates": list([near, exact]),
    "/api/duplicates/preview": preview,
    "/api/duplicates/trash": (init?: RequestInit) =>
      (JSON.parse(String(init?.body)) as { token: string }).token === "t1"
        ? new Response(
            JSON.stringify({
              detail: { message: "The duplicates changed since you looked: here they are again.", preview: fresh },
            }),
            { status: 409, headers: { "Content-Type": "application/json" } },
          )
        : { ok: true, done: true },
  });
  await userEvent.click(await screen.findByRole("button", { name: /^Move all/ }));
  await userEvent.click(await screen.findByRole("button", { name: "Move 3 files to Trash" }));
  const dialog = await screen.findByRole("dialog");
  expect(await within(dialog).findByText("The duplicates changed since you looked: here they are again.")).toBeTruthy();
  await userEvent.click(within(dialog).getByRole("button", { name: "Move 2 files to Trash" }));
  expect(sent(fetch, "/api/duplicates/trash")).toEqual({ token: "t2" });
});

test("the dock button is disabled with nothing to move", async () => {
  show({ "/api/duplicates": list([{ ...near, skipped: true }]) });
  const button = await screen.findByRole("button", { name: "Move all 0 extras to Trash…" });
  expect(button.hasAttribute("disabled") || button.getAttribute("aria-disabled") === "true").toBe(true);
});

test("no title attributes on the page", async () => {
  const { view } = show({ "/api/duplicates": list([near, exact]) });
  await screen.findAllByRole("group");
  expect(view.container.querySelector("[title]")).toBeNull();
});
