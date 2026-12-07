// SPDX-License-Identifier: AGPL-3.0-or-later
// Answers the page's API calls from a table, for tests.
import { vi } from "vitest";

/** A route's answer: JSON, or a function of the request giving JSON or a whole Response (a 409, say). */
export type Route = unknown | ((init?: RequestInit) => unknown);

export function mockApi(routes: Record<string, Route>) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const path = String(input);
    if (!(path in routes)) return new Response("not found", { status: 404 });
    const route = routes[path];
    const answer = typeof route === "function" ? (route as (i?: RequestInit) => unknown)(init) : route;
    if (answer instanceof Response) return answer;
    return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}
