// SPDX-License-Identifier: Apache-2.0
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { savedTheme, ThemeSetting } from "../src/index.ts";

const shown = () => document.documentElement.getAttribute("data-theme");

afterEach(() => {
  localStorage.clear();
  document.documentElement.removeAttribute("data-theme");
});

test("System until a choice is made; Light and Dark show at once and are kept", async () => {
  const { unmount } = render(<ThemeSetting app="HomePix" />);
  expect(screen.getByRole("heading", { name: "Theme" })).toBeInTheDocument();
  expect(screen.getByRole("radio", { name: "System" })).toBeChecked();
  await userEvent.click(screen.getByRole("radio", { name: "Dark" }));
  expect(shown()).toBe("night");
  expect(savedTheme("HomePix")).toBe("night");
  await userEvent.click(screen.getByRole("radio", { name: "Light" }));
  expect(shown()).toBe("day");
  unmount();
  render(<ThemeSetting app="HomePix" />);
  expect(screen.getByRole("radio", { name: "Light" })).toBeChecked();
});

test("System forgets the choice", async () => {
  localStorage.setItem("homepix-theme", "night");
  render(<ThemeSetting app="HomePix" />);
  await userEvent.click(screen.getByRole("radio", { name: "System" }));
  expect(shown()).toBeNull();
  expect(localStorage.getItem("homepix-theme")).toBeNull();
});
