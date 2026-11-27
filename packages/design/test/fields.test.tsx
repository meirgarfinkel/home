// SPDX-License-Identifier: Apache-2.0
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ProgressLine, SearchField, TextField } from "../src/index.ts";

test("a text field is found by its label and takes typing", async () => {
  const user = userEvent.setup();
  render(<TextField label="Name" />);
  const input = screen.getByRole("textbox", { name: "Name" });
  await user.type(input, "Dad's phone");
  expect(input).toHaveValue("Dad's phone");
});

test("a text field shows its label as visible text", () => {
  render(<TextField label="Name" description="Shown in the status line" />);
  expect(screen.getByText("Name")).toBeVisible();
  expect(screen.getByText("Shown in the status line")).toBeVisible();
});

test("a search field clears on Escape", async () => {
  const user = userEvent.setup();
  render(<SearchField label="Search" />);
  const input = screen.getByRole("searchbox", { name: "Search" });
  await user.type(input, "dog on the beach");
  await user.keyboard("{Escape}");
  expect(input).toHaveValue("");
});

test("a search field clears with its clear button", async () => {
  const user = userEvent.setup();
  render(<SearchField label="Search" />);
  const input = screen.getByRole("searchbox", { name: "Search" });
  await user.type(input, "snow");
  await user.click(screen.getByRole("button", { name: "Clear search" }));
  expect(input).toHaveValue("");
});

test("a progress line with a value reports it", () => {
  render(<ProgressLine label="Indexing 312 of 1,204" value={312} maxValue={1204} />);
  const bar = screen.getByRole("progressbar", { name: "Indexing 312 of 1,204" });
  expect(bar).toHaveAttribute("aria-valuenow", "312");
  expect(screen.getByText("Indexing 312 of 1,204")).toBeVisible();
});

test("a progress line without a value is indeterminate", () => {
  render(<ProgressLine label="Checking for changes" />);
  expect(screen.getByRole("progressbar", { name: "Checking for changes" })).not.toHaveAttribute("aria-valuenow");
});
