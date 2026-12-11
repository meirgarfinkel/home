// SPDX-License-Identifier: AGPL-3.0-or-later
import { act, renderHook, waitFor } from "@testing-library/react";
import { vi } from "vitest";
import { useTimeline } from "../src/timeline/useTimeline.ts";

const status = { state: "idle", done: 0, total: 0, scanning: null, offline: [], unreadable: 0, message: null };
const thumbs = { format: "webp", sizes: [256, 640] };
const month = (n: number) => ({
  ids: Array.from({ length: n }, (_, i) => i),
  kinds: "p".repeat(n),
  durations: {},
  fingerprints: Array.from({ length: n }, (_, i) => String(i).padStart(40, "0")),
  shapes: Array.from({ length: 2 * n }, (_, i) => (i % 2 ? 3 : 4)),
});

afterEach(() => vi.unstubAllGlobals());

function serve(state: { count: number }) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
    const path = String(input);
    if (path === "/api/timeline")
      return Response.json({ months: [{ month: "2026-03", count: state.count }], status, thumbs });
    if (path === "/api/timeline/2026-03") return Response.json(month(state.count));
    return new Response("", { status: 404 });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

test("a poll that brings the same months keeps the same list, so nothing re-lays out", async () => {
  serve({ count: 3 });
  const { result } = renderHook(() => useTimeline());
  await waitFor(() => expect(result.current.data).not.toBeNull());
  const first = result.current.data!.months;
  await act(() => result.current.refresh());
  expect(result.current.data!.months).toBe(first);
});

test("a month whose count changed is fetched again, and shows its old tiles meanwhile", async () => {
  const state = { count: 3 };
  const fetchMock = serve(state);
  const { result } = renderHook(() => useTimeline());
  await waitFor(() => expect(result.current.data).not.toBeNull());
  act(() => result.current.want(["2026-03"]));
  await waitFor(() => expect(result.current.items("2026-03")?.ids).toHaveLength(3));

  state.count = 5;
  await act(() => result.current.refresh());
  expect(result.current.items("2026-03")?.ids).toHaveLength(3); // the old tiles stay meanwhile
  act(() => result.current.want(["2026-03"]));
  await waitFor(() => expect(result.current.items("2026-03")?.ids).toHaveLength(5));
  expect(fetchMock.mock.calls.filter(([u]) => String(u) === "/api/timeline/2026-03")).toHaveLength(2);
});

test("patch swaps one photo's fingerprint and shape (a rotated photo), asking nothing again", async () => {
  const fetchMock = serve({ count: 3 });
  const { result } = renderHook(() => useTimeline());
  await waitFor(() => expect(result.current.data).not.toBeNull());
  act(() => result.current.want(["2026-03"]));
  await waitFor(() => expect(result.current.items("2026-03")?.ids).toHaveLength(3));
  const asked = fetchMock.mock.calls.length;
  act(() => result.current.patch("2026-03", 1, "f".repeat(40), [3, 4]));
  const list = result.current.items("2026-03")!;
  expect(list.fingerprints[1]).toBe("f".repeat(40));
  expect(list.fingerprints[0]).toBe("0".repeat(40));
  expect(list.shapes?.slice(2, 4)).toEqual([3, 4]);
  expect(fetchMock.mock.calls.length).toBe(asked);
});

test("reload asks a month again though its count is the same (a rotate still queued when it answered)", async () => {
  const fetchMock = serve({ count: 3 });
  const { result } = renderHook(() => useTimeline());
  await waitFor(() => expect(result.current.data).not.toBeNull());
  act(() => result.current.want(["2026-03"]));
  await waitFor(() => expect(result.current.items("2026-03")?.ids).toHaveLength(3));
  act(() => result.current.reload("2026-03"));
  await waitFor(() =>
    expect(fetchMock.mock.calls.filter(([u]) => String(u) === "/api/timeline/2026-03")).toHaveLength(2),
  );
});
