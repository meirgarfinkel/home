// SPDX-License-Identifier: AGPL-3.0-or-later
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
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

// --- Shift-click ranges, and dragging a rectangle (the old homepix's) --------------------------------------

const five = page({
  sections: [
    { key: "screenshots", title: "Screenshots", ids: [1, 2, 3, 4, 5], fingerprints: ["a", "b", "c", "d", "e"] },
  ],
  total: 5,
});
const pressed = () =>
  screen
    .getAllByRole("button", { pressed: true })
    .map((b) => b.getAttribute("aria-label"))
    .sort();

test("a shift-click selects everything from the last photo tapped to it", async () => {
  show({ "/api/declutter": five });
  await userEvent.click(await tile("Screenshots, photo 2"));
  const user = userEvent.setup();
  await user.keyboard("{Shift>}");
  await user.click(screen.getByRole("button", { name: "Screenshots, photo 4" }));
  await user.keyboard("{/Shift}");
  expect(pressed()).toEqual(["Screenshots, photo 2", "Screenshots, photo 3", "Screenshots, photo 4"]);
  expect(screen.getByRole("button", { name: "Keep 3" })).toBeInTheDocument();
});

/** The area 1000 × 600 at the page's top left; each tile where the page put it (its style). */
function layOut() {
  vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(1000);
  vi.spyOn(HTMLElement.prototype, "clientHeight", "get").mockReturnValue(600);
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
    const tile = this.dataset.tickId !== undefined;
    const box = tile
      ? {
          x: Number.parseFloat(this.style.left),
          y: Number.parseFloat(this.style.top),
          width: Number.parseFloat(this.style.width),
          height: Number.parseFloat(this.style.height),
        }
      : { x: 0, y: 0, width: 1000, height: 600 };
    return { ...box, left: box.x, top: box.y, right: box.x + box.width, bottom: box.y + box.height, toJSON() {} };
  });
}

const centre = (el: HTMLElement) => {
  const r = el.getBoundingClientRect();
  return { x: r.left + r.width / 2, y: r.top + r.height / 2 };
};

function drag(from: HTMLElement, to: HTMLElement) {
  const mouse = { pointerType: "mouse", button: 0, buttons: 1, bubbles: true, pointerId: 1 };
  const a = centre(from);
  const b = centre(to);
  act(() => {
    from.dispatchEvent(new PointerEvent("pointerdown", { ...mouse, clientX: a.x, clientY: a.y }));
    from.dispatchEvent(new PointerEvent("pointermove", { ...mouse, clientX: b.x, clientY: b.y }));
  });
  expect(document.querySelector(".hp-sweep")).not.toBeNull(); // (the light blue rectangle)
  act(() => {
    from.dispatchEvent(new PointerEvent("pointerup", { ...mouse, buttons: 0, clientX: b.x, clientY: b.y }));
  });
  fireEvent.click(from); // (the click that ends a drag doesn't tick the first photo again)
}

test("dragging from an unselected photo selects every photo the rectangle touches", async () => {
  layOut();
  show({ "/api/declutter": five });
  drag(await tile("Screenshots, photo 2"), await tile("Screenshots, photo 4"));
  expect(pressed()).toEqual(["Screenshots, photo 2", "Screenshots, photo 3", "Screenshots, photo 4"]);
  expect(document.querySelector(".hp-sweep")).toBeNull();
  vi.restoreAllMocks();
});

test("dragging from a selected photo unselects those the rectangle touches", async () => {
  layOut();
  show({ "/api/declutter": five });
  for (const n of [1, 2, 3]) await userEvent.click(await tile(`Screenshots, photo ${n}`));
  drag(await tile("Screenshots, photo 2"), await tile("Screenshots, photo 3"));
  expect(pressed()).toEqual(["Screenshots, photo 1"]);
  vi.restoreAllMocks();
});

test("a long list draws only the rows on screen", async () => {
  layOut();
  const ids = Array.from({ length: 2000 }, (_, i) => i + 1);
  show({
    "/api/declutter": page({
      sections: [{ key: "screenshots", title: "Screenshots", ids, fingerprints: ids.map((i) => `f${i}`) }],
      total: 2000,
    }),
  });
  await tile("Screenshots, photo 1");
  await waitFor(() => expect(screen.getAllByRole("button", { pressed: false }).length).toBeLessThan(200));
  vi.restoreAllMocks();
});

test("the count and the hint share one line", async () => {
  show({ "/api/declutter": page() });
  const hint = await screen.findByText("Select photos, then keep them or move them to the Trash.");
  expect(hint.closest(".hp-clutter-act")?.textContent).toContain("3 photos");
});
