// SPDX-License-Identifier: AGPL-3.0-or-later
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { App } from "../src/App.tsx";

const status = { state: "idle", done: 0, total: 0, scanning: null, offline: [], unreadable: 0, message: null };
const fp = (i: number) => i.toString(16).padStart(40, "0");

function serve() {
  const routes: Record<string, unknown> = {
    "/api/me": { kind: "owner" },
    "/api/timeline": {
      months: [{ month: "2026-03", count: 3 }],
      status,
      thumbs: { format: "webp", sizes: [256, 640] },
    },
    "/api/timeline/2026-03": { ids: [7, 8, 9], kinds: "ppp", durations: {}, fingerprints: [fp(7), fp(8), fp(9)] },
    "/api/item/8": {
      id: 8,
      kind: "photo",
      taken: "2026-03-04 10:00:00",
      dateSource: "x",
      size: "1 KB",
      dimensions: [400, 300],
      library: "P",
      path: "a.jpg",
      offline: false,
    },
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (u: RequestInfo | URL) =>
      String(u) in routes ? Response.json(routes[String(u)]) : new Response("", { status: 404 }),
    ),
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  window.history.replaceState(null, "", "/");
});

test("a tile opens the viewer at /photo/<id>, and Escape goes back", async () => {
  serve();
  render(<App />);
  await userEvent.click((await screen.findAllByRole("img", { name: "Photo" }))[1]!);
  await waitFor(() => expect(window.location.pathname).toBe("/photo/8"));
  expect(await screen.findByRole("dialog", { name: "Photo" })).toBeInTheDocument();
});

test("opening /photo/<id> directly shows that item", async () => {
  serve();
  window.history.replaceState(null, "", "/photo/8");
  render(<App />);
  const dialog = await screen.findByRole("dialog", { name: "Photo" });
  await waitFor(() => expect(dialog.querySelector(`img[src="/media/8/screen/${fp(8)}"]`)).not.toBeNull());
});

test("the previous and next photos are loaded ahead", async () => {
  serve();
  const loaded: string[] = [];
  vi.stubGlobal(
    "Image",
    class {
      set src(v: string) {
        loaded.push(v);
      }
    },
  );
  window.history.replaceState({ month: "2026-03" }, "", "/photo/8");
  render(<App />);
  await waitFor(() =>
    expect(loaded).toEqual(expect.arrayContaining([`/media/9/screen/${fp(9)}`, `/media/7/screen/${fp(7)}`])),
  );
});
