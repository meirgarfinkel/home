// SPDX-License-Identifier: AGPL-3.0-or-later
import { renderHook, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import { useTimeline } from "../src/timeline/useTimeline.ts";
import { useItems } from "../src/viewer/useItems.ts";

const status = { state: "idle", done: 0, total: 0, scanning: null, offline: [], unreadable: 0, message: null };
const fp = (i: number) => i.toString(16).padStart(40, "0");
const month = (ids: number[], kinds?: string) => ({
  ids,
  kinds: kinds ?? "p".repeat(ids.length),
  durations: {},
  fingerprints: ids.map(fp),
});

function serve() {
  const routes: Record<string, unknown> = {
    "/api/timeline": {
      months: [
        { month: "2026-03", count: 2 },
        { month: "2026-01", count: 1 },
        { month: "2025-12", count: 2 },
      ],
      status,
      thumbs: { format: "webp", sizes: [256, 640] },
    },
    "/api/timeline/2026-03": month([30, 31], "pv"),
    "/api/timeline/2026-01": month([10]),
    "/api/timeline/2025-12": month([1, 2]),
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (u: RequestInfo | URL) =>
      String(u) in routes ? Response.json(routes[String(u)]) : new Response("", { status: 404 }),
    ),
  );
}

afterEach(() => vi.unstubAllGlobals());

function setup(at: { id: number; month: string }) {
  serve();
  return renderHook(() => {
    const timeline = useTimeline();
    return useItems(timeline, at);
  });
}

test("the current item knows its kind and fingerprint", async () => {
  const { result } = setup({ id: 31, month: "2026-03" });
  await waitFor(() => expect(result.current.current?.kind).toBe("v"));
  expect(result.current.current?.fingerprint).toBe(fp(31));
});

test("next and previous cross months, and the ends have nowhere to go", async () => {
  const last = setup({ id: 31, month: "2026-03" });
  await waitFor(() => expect(last.result.current.next).toEqual({ id: 10, month: "2026-01" }));
  expect(last.result.current.prev).toEqual({ id: 30, month: "2026-03" });

  const first = setup({ id: 30, month: "2026-03" });
  await waitFor(() => expect(first.result.current.current).not.toBeNull());
  expect(first.result.current.prev).toBeNull();

  const oldest = setup({ id: 2, month: "2025-12" });
  await waitFor(() => expect(oldest.result.current.prev).toEqual({ id: 1, month: "2025-12" }));
  expect(oldest.result.current.next).toBeNull();

  const across = setup({ id: 1, month: "2025-12" });
  await waitFor(() => expect(across.result.current.prev).toEqual({ id: 10, month: "2026-01" }));
});

test("first and last are the library's ends", async () => {
  const { result } = setup({ id: 10, month: "2026-01" });
  await waitFor(() => expect(result.current.last).toEqual({ id: 2, month: "2025-12" }));
  expect(result.current.first).toEqual({ id: 30, month: "2026-03" });
});
