// SPDX-License-Identifier: AGPL-3.0-or-later
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { offsetOf, rows } from "../src/timeline/layout.ts";
import { Scrubber } from "../src/timeline/Scrubber.tsx";

// 15 years, one month each with 40 photos, newest first
const months = Array.from({ length: 15 }, (_, i) => ({ month: `${2025 - i}-06`, count: 40 }));
const r = rows(months, 5, 100, 3, 52);

function setup(height = 300, at = 0) {
  const scrollTo = vi.fn();
  render(<Scrubber rows={r} months={months} height={height} offset={at} scrollTo={scrollTo} />);
  return scrollTo;
}

test("years are labelled as visible text, newest at the top", () => {
  setup(1500);
  const labels = screen.getAllByText(/^\d{4}$/).map((e) => e.textContent);
  expect(labels).toEqual(months.map((m) => m.month.slice(0, 4)));
});

test("crowded years never overlap", () => {
  setup(120);
  const tops = screen.getAllByText(/^\d{4}$/).map((e) => Number.parseFloat((e as HTMLElement).style.top));
  for (let i = 1; i < tops.length; i++) expect(tops[i]! - tops[i - 1]!).toBeGreaterThanOrEqual(14);
  expect(tops.length).toBeLessThan(15);
});

test("dragging shows the month there and letting go jumps to it", () => {
  const scrollTo = setup(300);
  const rail = screen.getByRole("slider");
  const total = r.at(-1)!.top + r.at(-1)!.height;
  const y = (offsetOf(r, "2018-06") / total) * 300 + 2;
  fireEvent.pointerDown(rail, { clientY: 0, pointerId: 1 });
  fireEvent.pointerMove(rail, { clientY: y, pointerId: 1 });
  expect(screen.getByText("June 2018")).toBeInTheDocument();
  fireEvent.pointerUp(rail, { clientY: y, pointerId: 1 });
  expect(scrollTo).toHaveBeenLastCalledWith(offsetOf(r, "2018-06"));
  expect(screen.queryByText("June 2018")).toBeNull();
});

test("the keyboard moves a month or a year and says where", async () => {
  const scrollTo = setup(300, offsetOf(r, "2020-06"));
  const rail = screen.getByRole("slider");
  expect(rail).toHaveAttribute("aria-valuetext", "June 2020");
  rail.focus();
  await userEvent.keyboard("{ArrowDown}");
  expect(scrollTo).toHaveBeenLastCalledWith(offsetOf(r, "2019-06"));
  await userEvent.keyboard("{ArrowUp}");
  expect(scrollTo).toHaveBeenLastCalledWith(offsetOf(r, "2021-06"));
  await userEvent.keyboard("{PageDown}");
  expect(scrollTo).toHaveBeenLastCalledWith(offsetOf(r, "2019-06"));
  await userEvent.keyboard("{End}");
  expect(scrollTo).toHaveBeenLastCalledWith(offsetOf(r, "2011-06"));
});

test("no tooltips", () => {
  setup();
  expect(document.querySelector("[title]")).toBeNull();
});

test("at the very end it says the oldest month, even when that month can't reach the top", () => {
  setup(300, Number.MAX_SAFE_INTEGER);
  expect(screen.getByRole("slider")).toHaveAttribute("aria-valuetext", "June 2011");
  const mark = document.querySelector<HTMLElement>(".hp-scrubber__now")!;
  expect(Number.parseFloat(mark.style.top)).toBeLessThanOrEqual(300);
});
