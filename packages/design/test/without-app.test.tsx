// SPDX-License-Identifier: Apache-2.0
import { render, screen } from "@testing-library/react";
import { WithoutApp } from "../src/index.ts";

test("it says how to open the app in a browser, with its address", () => {
  render(<WithoutApp address="https://homepix.tail1.ts.net" />);
  const title = screen.getByRole("heading", { name: "For use without the app" });
  expect(title.nextSibling).toHaveTextContent("Download Tailscale and sign in, then open https://homepix.tail1.ts.net");
});
