// SPDX-License-Identifier: Apache-2.0
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AutoStart } from "../src/index.ts";

test("it names the app, and says what it's turned to", async () => {
  const turned = vi.fn();
  render(<AutoStart app="HomePix" isOn={false} onChange={turned} />);
  expect(screen.getByRole("heading", { name: "Auto start" })).toBeInTheDocument();
  await userEvent.click(screen.getByRole("switch", { name: "Start HomePix when you log in to this computer" }));
  expect(turned).toHaveBeenCalledWith(true);
});
