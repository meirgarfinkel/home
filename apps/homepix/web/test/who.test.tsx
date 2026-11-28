// SPDX-License-Identifier: AGPL-3.0-or-later
import { render, screen } from "@testing-library/react";
import { Who } from "../src/Who.tsx";

test("the owner sees This computer", () => {
  render(<Who me={{ kind: "owner" }} />);
  expect(screen.getByRole("heading", { name: "This computer" })).toBeInTheDocument();
});

test("a tailnet visitor sees their name and device", () => {
  render(<Who me={{ kind: "tailnet", login: "zoe@example.com", name: "Zoë 李雷", device: "Zoë's Pixel" }} />);
  expect(screen.getByRole("heading", { name: "Signed in as Zoë 李雷" })).toBeInTheDocument();
  expect(screen.getByText("on Zoë's Pixel")).toBeInTheDocument();
});

test("without a display name the account is shown", () => {
  render(<Who me={{ kind: "tailnet", login: "zoe@example.com", name: null, device: "pixel" }} />);
  expect(screen.getByRole("heading", { name: "Signed in as zoe@example.com" })).toBeInTheDocument();
});
