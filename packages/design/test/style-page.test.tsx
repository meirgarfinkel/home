// SPDX-License-Identifier: Apache-2.0
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { StylePage } from "../style-page/StylePage.tsx";

const allFive = ["rest", "hover", "pressed", "focus", "disabled"];
const sections: [name: string, testId: string, states: string[]][] = [
  ["Button", "button", allFive],
  ["Pebble", "pebble", allFive],
  ["Segmented control", "segmented-control", allFive],
  ["Switch", "switch", allFive],
  ["Checkbox", "checkbox", allFive],
  ["Slider", "slider", allFive],
  ["Text field", "text-field", ["rest", "focus", "disabled"]],
  ["Search field", "search-field", ["rest", "focus", "disabled"]],
  ["Progress line", "progress-line", ["rest"]],
  ["Bar", "bar", ["rest"]],
  ["Menu", "menu", ["rest", "hover", "disabled"]],
  ["Dialog", "dialog", ["rest"]],
];

test.each(sections)("the %s section shows its states as visible text", (name, testId, states) => {
  render(<StylePage />);
  const section = screen.getByTestId(`section-${testId}`);
  expect(within(section).getByRole("heading", { name })).toBeVisible();
  for (const state of states) expect(within(section).getAllByText(state, { exact: true }).length).toBeGreaterThan(0);
});

test("the page shows the layers and a plain photo strip", () => {
  render(<StylePage />);
  expect(screen.getByTestId("section-layers")).toBeInTheDocument();
  expect(screen.getByTestId("photo-strip").children).toHaveLength(14);
});

test("choosing Night sets the night theme", async () => {
  const user = userEvent.setup();
  render(<StylePage />);
  await user.click(screen.getByRole("radio", { name: "Night" }));
  expect(document.documentElement.getAttribute("data-theme")).toBe("night");
});
