// SPDX-License-Identifier: AGPL-3.0-or-later
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { App } from "../src/App.tsx";
import type { SearchResult } from "../src/api.ts";
import { SearchBox } from "../src/search/SearchBox.tsx";
import { mockApi } from "./fetch.ts";

const timeline = {
  months: [{ month: "2026-05", count: 2 }],
  status: { state: "idle", done: 0, total: 0, offline: [], unreadable: 0 },
  thumbs: { format: "webp", sizes: [256, 640] },
};

function result(over: Partial<SearchResult> = {}): SearchResult {
  return {
    parts: ["Ann Lee", "2026", '"boat"'],
    which: [],
    groups: [
      { key: "matches", title: null, ids: [1, 2], kinds: "pp", durations: {}, fingerprints: ["aa", "bb"], shapes: [] },
    ],
    total: 2,
    reading: { done: 10, total: 10 },
    problem: null,
    nothing: null,
    ...over,
  };
}

const q = (text: string) => `/api/search?q=${encodeURIComponent(text)}`;

function openAt(text: string, routes: Record<string, unknown>) {
  window.history.pushState(null, "", `/search?q=${encodeURIComponent(text)}`);
  return mockApi({ "/api/me": { kind: "owner" }, "/api/timeline": timeline, ...routes });
}

afterEach(() => {
  vi.unstubAllGlobals();
  window.history.pushState(null, "", "/");
});

test("the line says how the search was read", async () => {
  openAt("ann lee boat 2026", { [q("ann lee boat 2026")]: result() });
  render(<App />);
  expect(await screen.findByText('Ann Lee · 2026 · "boat" · 2 photos')).toBeInTheDocument();
});

test("one photo is a photo", async () => {
  const one = result({ total: 1 });
  openAt("boat", { [q("boat")]: { ...one, parts: ['"boat"'] } });
  render(<App />);
  expect(await screen.findByText('"boat" · 1 photo')).toBeInTheDocument();
});

test("a shared first name asks which, and a tap searches that name", async () => {
  const which = result({ which: [{ word: "meir", names: ["Meir Cohen", "Meir Garfinkel"] }], groups: [], total: 0 });
  const fetchMock = openAt("meir on a boat", {
    [q("meir on a boat")]: which,
    [q("Meir Cohen on a boat")]: result(),
  });
  render(<App />);
  expect(await screen.findByText("Which Meir?")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Meir Cohen" }));
  expect(new URLSearchParams(window.location.search).get("q")).toBe("Meir Cohen on a boat");
  expect(fetchMock).toHaveBeenCalledWith(q("Meir Cohen on a boat"));
});

test("while reading it says how many are left", async () => {
  openAt("boat", { [q("boat")]: result({ reading: { done: 54878, total: 60678 } }) });
  render(<App />);
  expect(await screen.findByText("Still reading 5,800 of 60,678 photos for search")).toBeInTheDocument();
});

test("nothing found says so", async () => {
  const none = result({ groups: [], total: 0, nothing: "No photos of Ann Lee in 1990." });
  openAt("ann lee 1990", { [q("ann lee 1990")]: none });
  render(<App />);
  expect(await screen.findByText("No photos of Ann Lee in 1990.")).toBeInTheDocument();
});

test("a problem is said as given", async () => {
  const problem = "Search by description isn't ready yet: couldn't download clip_text.onnx (no network)";
  openAt("boat", { [q("boat")]: result({ groups: [], total: 0, problem }) });
  render(<App />);
  expect(await screen.findByText(problem)).toBeInTheDocument();
});

test("Possibly related has its heading", async () => {
  const related = result({
    groups: [
      ...result().groups,
      { key: "related", title: "Possibly related", ids: [3], kinds: "p", durations: {}, fingerprints: ["cc"] },
    ],
    total: 3,
  });
  openAt("boat", { [q("boat")]: related });
  render(<App />);
  expect(await screen.findByRole("heading", { name: "Possibly related" })).toBeInTheDocument();
});

test("typing a search on the computer goes to its results", async () => {
  mockApi({ "/api/me": { kind: "owner" }, "/api/timeline": timeline, [q("boat")]: result() });
  render(<App />);
  const field = await screen.findByRole("searchbox", { name: "Search" });
  await userEvent.type(field, "boat{Enter}");
  expect(window.location.pathname).toBe("/search");
  expect(new URLSearchParams(window.location.search).get("q")).toBe("boat");
  expect(await screen.findByText('Ann Lee · 2026 · "boat" · 2 photos')).toBeInTheDocument();
});

test("on a phone the search icon opens the field", async () => {
  const go = vi.fn();
  render(<SearchBox touch value="" onSearch={go} />);
  expect(screen.queryByRole("searchbox")).toBeNull();
  const icon = screen.getByRole("button", { name: "Search" });
  expect(icon).not.toHaveAttribute("title");
  await userEvent.click(icon);
  await userEvent.type(screen.getByRole("searchbox", { name: "Search" }), "beach{Enter}");
  expect(go).toHaveBeenCalledWith("beach");
});

/** The page's API from a table, with the search answered by `answer` (a promise per call). */
function stubSearch(answer: (path: string, n: number) => Promise<Response>) {
  const base = { "/api/me": { kind: "owner" }, "/api/timeline": timeline } as Record<string, unknown>;
  let n = 0;
  const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
    const path = String(input);
    if (path.startsWith("/api/search")) return answer(path, n++);
    if (!(path in base)) return new Response("not found", { status: 404 });
    return new Response(JSON.stringify(base[path]), { headers: { "Content-Type": "application/json" } });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}
const json = (body: unknown) => new Response(JSON.stringify(body), { headers: { "Content-Type": "application/json" } });

test("while the answer is on its way it says it's searching", async () => {
  window.history.pushState(null, "", "/search?q=boat");
  stubSearch(() => new Promise(() => {}));
  render(<App />);
  expect(await screen.findByText("Searching…")).toBeInTheDocument();
});

test("after HomePix didn't answer, searching the same words again tries again", async () => {
  window.history.pushState(null, "", "/search?q=boat");
  stubSearch(async (_, n) =>
    n === 0 ? new Response("down", { status: 502 }) : json({ ...result(), parts: ['"boat"'] }),
  );
  render(<App />);
  expect(await screen.findByText("HomePix isn't answering. Try again in a moment.")).toBeInTheDocument();
  await userEvent.type(screen.getByRole("searchbox"), "{Enter}");
  expect(await screen.findByText('"boat" · 2 photos')).toBeInTheDocument();
});

test("a slow answer to an earlier search doesn't replace a later one's", async () => {
  window.history.pushState(null, "", "/search?q=boat");
  let slow: (r: Response) => void = () => {};
  stubSearch((path) =>
    path === q("boat")
      ? new Promise((resolve) => {
          slow = resolve;
        })
      : Promise.resolve(json({ ...result(), parts: ['"beach"'] })),
  );
  render(<App />);
  const box = await screen.findByRole("searchbox");
  await userEvent.clear(box);
  await userEvent.type(box, "beach{Enter}");
  expect(await screen.findByText('"beach" · 2 photos')).toBeInTheDocument();
  slow(json({ ...result(), parts: ['"boat"'] }));
  await new Promise((r) => setTimeout(r, 50));
  expect(screen.queryByText('"boat" · 2 photos')).not.toBeInTheDocument();
  expect(screen.getByText('"beach" · 2 photos')).toBeInTheDocument();
});

test("a search by people or dates has the scrubber, as the library does", async () => {
  const months = result({
    parts: ["Ann Lee"],
    groups: [
      { key: "2026-05", title: null, ids: [1], kinds: "p", durations: {}, fingerprints: ["aa"], shapes: [] },
      { key: "2025-03", title: null, ids: [2], kinds: "p", durations: {}, fingerprints: ["bb"], shapes: [] },
      { key: "undated", title: "No date", ids: [3], kinds: "p", durations: {}, fingerprints: ["cc"], shapes: [] },
    ],
    total: 3,
  });
  openAt("ann lee", { [q("ann lee")]: months });
  render(<App />);
  expect(await screen.findByRole("slider", { name: "Jump to a date" })).toBeInTheDocument();
  expect(screen.getByText("2025")).toBeInTheDocument();
});

test("a search by description, best first, has no scrubber (its order isn't by date)", async () => {
  openAt("boat", { [q("boat")]: { ...result(), parts: ['"boat"'] } });
  render(<App />);
  await screen.findByText('"boat" · 2 photos');
  expect(screen.queryByRole("slider", { name: "Jump to a date" })).not.toBeInTheDocument();
});

test("✕ on a search goes back to the whole library", async () => {
  openAt("boat", { [q("boat")]: { ...result(), parts: ['"boat"'] } });
  render(<App />);
  await screen.findByText('"boat" · 2 photos');
  await userEvent.click(screen.getByRole("button", { name: "Clear search" }));
  expect(window.location.pathname).toBe("/");
  expect(screen.queryByText('"boat" · 2 photos')).not.toBeInTheDocument();
});

test("erasing a search's words goes back to the whole library", async () => {
  openAt("boat", { [q("boat")]: { ...result(), parts: ['"boat"'] } });
  render(<App />);
  await screen.findByText('"boat" · 2 photos');
  await userEvent.type(screen.getByRole("searchbox"), "{Backspace}{Backspace}{Backspace}");
  expect(window.location.pathname).toBe("/search");
  await userEvent.type(screen.getByRole("searchbox"), "{Backspace}");
  expect(window.location.pathname).toBe("/");
});
