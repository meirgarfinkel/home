// SPDX-License-Identifier: AGPL-3.0-or-later
import { render, screen } from "@testing-library/react";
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

test("when ready it shows the two steps with their QR codes and the address as text", async () => {
  mockApi({ "/api/phone": { ...base, state: "ready", address: "https://homepix.tail1.ts.net" } });
  render(<Phone />);
  expect(await screen.findByRole("heading", { name: "1. Install Tailscale on your phone" })).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "2. Open homepix on your phone" })).toBeInTheDocument();
  expect(screen.getByText("https://homepix.tail1.ts.net")).toBeInTheDocument();
  expect(screen.getByRole("img", { name: "QR code: install Tailscale" })).toHaveAttribute(
    "src",
    "/api/qr?for=tailscale",
  );
  expect(screen.getByRole("img", { name: "QR code: open homepix" })).toHaveAttribute("src", "/api/qr?for=address");
});

test("an error is shown in plain words", async () => {
  mockApi({ "/api/phone": { ...base, state: "error", message: "The Tailscale part of homepix keeps stopping." } });
  render(<Phone />);
  expect(await screen.findByText("The Tailscale part of homepix keeps stopping.")).toBeInTheDocument();
  expect(screen.getByText("homepix still works on this computer.")).toBeInTheDocument();
});

test("nothing has a hover tooltip", async () => {
  mockApi({ "/api/phone": { ...base, state: "ready", address: "https://homepix.tail1.ts.net" } });
  const { container } = render(<Phone />);
  await screen.findByText("https://homepix.tail1.ts.net");
  expect(container.querySelector("[title]")).toBeNull();
});
