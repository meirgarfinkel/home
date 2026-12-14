// SPDX-License-Identifier: AGPL-3.0-or-later
import { render, screen } from "@testing-library/react";
import { vi } from "vitest";
import { Phone } from "../src/Phone.tsx";

afterEach(() => vi.unstubAllGlobals());

test("when ready it shows the app's two codes, then the address for use without the app", async () => {
  const ready = { state: "ready", signInUrl: null, message: null, address: "https://homedocs.tail1.ts.net" };
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(JSON.stringify(ready))),
  );
  render(<Phone />);
  await screen.findByRole("heading", { name: "For use without the app" });
  expect(screen.getAllByRole("heading").map((h) => h.textContent)).toEqual([
    "1. Get the HomeDocs app",
    "2. Scan this with the HomeDocs app",
    "For use without the app",
  ]);
  expect(screen.getByText("https://homedocs.tail1.ts.net")).toBeInTheDocument();
});
