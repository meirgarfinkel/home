// SPDX-License-Identifier: AGPL-3.0-or-later
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { Phone } from "../src/Phone.tsx";
import { mockApi } from "./fetch.ts";

const base = { signInUrl: null, address: null, message: null };

afterEach(() => vi.unstubAllGlobals());

test("while connecting it says so", async () => {
  mockApi({ "/api/phone": { ...base, state: "starting" } });
  render(<Phone />);
  expect(await screen.findByText("Connecting to Tailscale…")).toBeInTheDocument();
  expect(screen.getByRole("progressbar")).toBeInTheDocument();
});

test("before sign-in it offers to sign in with Tailscale", async () => {
  mockApi({ "/api/phone": { ...base, state: "needs-login", signInUrl: "https://login.tailscale.com/a/x" } });
  const open = vi.fn();
  vi.stubGlobal("open", open);
  render(<Phone />);
  await userEvent.click(await screen.findByRole("button", { name: "Sign in with Tailscale" }));
  expect(open).toHaveBeenCalledWith("https://login.tailscale.com/a/x", "_blank", "noopener");
});

const ready = { ...base, state: "ready", address: "https://homepix.tail1.ts.net" };

test("when ready it shows getting the app, then the pairing code to scan with it", async () => {
  mockApi({ "/api/phone": ready, "/api/phone/paired": null });
  render(<Phone />);
  const get = await screen.findByRole("heading", { name: "1. Get the HomePix app" });
  const scan = screen.getByRole("heading", { name: "2. Scan this with the HomePix app" });
  expect(get.compareDocumentPosition(scan) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  expect(screen.getByRole("img", { name: "QR code: get the HomePix app" })).toHaveAttribute("src", "/api/qr?for=app");
  expect(screen.getByRole("img", { name: "QR code: pair this phone" }).getAttribute("src")).toMatch(
    /^\/api\/qr\?for=pair/,
  );
  expect(screen.getByText("On iPhone, the app is installed from a Mac for now.")).toBeInTheDocument();
  expect(within(screen.getByRole("list")).queryByText(/(Install|Download) Tailscale/)).toBeNull(); // (the app has it built in)
});

test("when ready it shows the address for use without the app", async () => {
  mockApi({ "/api/phone": ready, "/api/phone/paired": null });
  render(<Phone />);
  expect(await screen.findByRole("heading", { name: "For use without the app" })).toBeInTheDocument();
  expect(screen.getByText("https://homepix.tail1.ts.net")).toBeInTheDocument();
});

test("once the phone has paired it says so, and shows a fresh code", async () => {
  let paired: unknown = { id: 2, name: "old phone" }; // (paired before the page opened: not this one)
  let asked = 0;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const body = String(input) === "/api/phone" ? ready : paired;
      if (String(input) === "/api/phone/paired") asked++;
      return new Response(JSON.stringify(body), { headers: { "Content-Type": "application/json" } });
    }),
  );
  vi.useFakeTimers({ shouldAdvanceTime: true });
  try {
    render(<Phone />);
    const qr = await screen.findByRole("img", { name: "QR code: pair this phone" });
    const before = qr.getAttribute("src");
    await vi.waitFor(() => expect(asked).toBeGreaterThan(0)); // (the page has seen the phone paired before)
    await vi.advanceTimersByTimeAsync(50); // (and handled its answer)
    expect(screen.queryByText(/Paired with/)).toBeNull();
    paired = { id: 3, name: "pixel" };
    await vi.advanceTimersByTimeAsync(2500);
    expect(await screen.findByText("Paired with pixel. Its photos will arrive in your library.")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: "QR code: pair this phone" }).getAttribute("src")).not.toBe(before);
  } finally {
    vi.useRealTimers();
  }
});

test("an error is shown in plain words", async () => {
  mockApi({ "/api/phone": { ...base, state: "error", message: "The Tailscale part of HomePix keeps stopping." } });
  render(<Phone />);
  expect(await screen.findByText("The Tailscale part of HomePix keeps stopping.")).toBeInTheDocument();
  expect(screen.getByText("HomePix still works on this computer.")).toBeInTheDocument();
});

test("nothing has a hover tooltip", async () => {
  mockApi({ "/api/phone": ready, "/api/phone/paired": null });
  const { container } = render(<Phone />);
  await screen.findByRole("heading", { name: "1. Get the HomePix app" });
  expect(container.querySelector("[title]")).toBeNull();
});
