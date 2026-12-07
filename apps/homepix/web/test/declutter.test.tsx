// SPDX-License-Identifier: AGPL-3.0-or-later
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import type { Declutter } from "../src/api.ts";
import { DeclutterPage } from "../src/declutter/DeclutterPage.tsx";
import { mockApi } from "./fetch.ts";

const thumbs = { format: "webp", sizes: [256, 640] };
const page = (over: Partial<Declutter> = {}): Declutter => ({
  sections: [
    { key: "ads", title: "Ads and flyers", ids: [7], fingerprints: ["fp7"] },
    { key: "screenshots", title: "Screenshots", ids: [1, 2], fingerprints: ["fp1", "fp2"] },
  ],
  total: 3,
  unread: 0,
  problem: null,
  ...over,
});

function sent(fetch: ReturnType<typeof mockApi>, path: string): unknown {
  const calls = fetch.mock.calls.filter((c) => String(c[0]) === path) as unknown as [string, RequestInit][];
  const call = calls.at(-1);
  return call ? JSON.parse(String(call[1].body ?? "null")) : undefined;
}

function show(routes: Record<string, unknown>, onOpen = vi.fn()) {
  const fetch = mockApi(routes);
  let version = 0;
  const changed = vi.fn(async (done: Promise<unknown>) => {
    await done.catch(() => {});
    version += 1;
    view.rerender(<DeclutterPage version={version} thumbs={thumbs} changed={changed} onOpen={onOpen} />);
  });
  const view = render(<DeclutterPage version={version} thumbs={thumbs} changed={changed} onOpen={onOpen} />);
  return { fetch, changed, onOpen };
}

const tile = (name: string) => screen.findByRole("button", { name });

afterEach(() => vi.unstubAllGlobals());

test("sections with their counts, nothing selected, the hint", async () => {
  show({ "/api/declutter": page() });
  expect(await screen.findByRole("heading", { name: "Screenshots · 2" })).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Ads and flyers · 1" })).toBeInTheDocument();
  expect(screen.getByText("3 photos")).toBeInTheDocument();
  expect(screen.getByText("Select photos, then keep them or move them to the Trash.")).toBeInTheDocument();
  for (const b of screen.getAllByRole("button", { pressed: false })) expect(b).toHaveAttribute("aria-pressed", "false");
  expect(screen.queryByRole("button", { name: /^Keep/ })).toBeNull();
});

test("a tap selects and shows Keep and Move; another unselects", async () => {
  show({ "/api/declutter": page() });
  const shot = await tile("Screenshots, photo 1");
  await userEvent.click(shot);
  expect(shot).toHaveAttribute("aria-pressed", "true");
  const keep = screen.getByRole("button", { name: "Keep 1" });
  const move = screen.getByRole("button", { name: "Move 1 to Trash" });
  expect(keep.compareDocumentPosition(move) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy(); // keep on the left
  expect(screen.queryByText("Select photos, then keep them or move them to the Trash.")).toBeNull();
  await userEvent.click(shot);
  expect(shot).toHaveAttribute("aria-pressed", "false");
  expect(screen.getByText("Select photos, then keep them or move them to the Trash.")).toBeInTheDocument();
});

test("Move N to Trash sends the selected in list order and clears the selection", async () => {
  const { fetch, changed } = show({
    "/api/declutter": page(),
    "/api/declutter/trash": { ok: true, done: true, unplugged: 0 },
  });
  await userEvent.click(await tile("Screenshots, photo 2"));
  await userEvent.click(await tile("Ads and flyers, photo 1"));
  await userEvent.click(screen.getByRole("button", { name: "Move 2 to Trash" }));
  await waitFor(() => expect(changed).toHaveBeenCalled());
  expect(sent(fetch, "/api/declutter/trash")).toEqual({ ids: [7, 2], fingerprints: ["fp7", "fp2"] });
  await waitFor(() => expect(screen.queryByRole("button", { name: /^Move/ })).toBeNull());
});

test("Keep N sends the selected", async () => {
  const { fetch, changed } = show({ "/api/declutter": page(), "/api/declutter/keep": { ok: true, done: true } });
  await userEvent.click(await tile("Screenshots, photo 1"));
  await userEvent.click(screen.getByRole("button", { name: "Keep 1" }));
  await waitFor(() => expect(changed).toHaveBeenCalled());
  expect(sent(fetch, "/api/declutter/keep")).toEqual({ ids: [1], fingerprints: ["fp1"] });
});

test("a photo on an unplugged drive is said", async () => {
  show({ "/api/declutter": page(), "/api/declutter/trash": { ok: true, done: true, unplugged: 1 } });
  await userEvent.click(await tile("Screenshots, photo 1"));
  await userEvent.click(screen.getByRole("button", { name: "Move 1 to Trash" }));
  expect(await screen.findByText("1 photo is on a drive that isn't plugged in.")).toBeInTheDocument();
});

test("nothing found, still reading, and a problem are said", async () => {
  show({ "/api/declutter": page({ sections: [], total: 0, unread: 5 }) });
  expect(await screen.findByText("Nothing here looks like clutter.")).toBeInTheDocument();
  expect(screen.getByText("Still reading 5 photos for search.")).toBeInTheDocument();
});

test("a problem is shown as it is", async () => {
  show({ "/api/declutter": page({ sections: [], total: 0, problem: "Declutter isn't ready yet: no model" }) });
  expect(await screen.findByText("Declutter isn't ready yet: no model")).toBeInTheDocument();
  expect(screen.queryByText("Nothing here looks like clutter.")).toBeNull();
});

test("a double click opens the photo, walking its section", async () => {
  const { onOpen } = show({ "/api/declutter": page() });
  fireEvent.doubleClick(await tile("Screenshots, photo 2"));
  expect(onOpen).toHaveBeenCalledWith(2, "screenshots");
});
