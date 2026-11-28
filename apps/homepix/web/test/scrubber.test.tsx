// SPDX-License-Identifier: AGPL-3.0-or-later
// The scrubber, as in the old homepix: every year gets room for its label, the rest is shared by size; short
// lines fill the gaps; the current year stands out; a bar shows what's on screen; click a year to go there;
// drag to follow live. The month shows only while pressing or dragging (no hover tooltips).
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { offsetOf, rows, totalHeight } from "../src/timeline/layout.ts";
import { fromBar, marks, Scrubber, toBar, yearBounds } from "../src/timeline/Scrubber.tsx";

// 15 years, one month each with 40 photos, newest first
const months = Array.from({ length: 15 }, (_, i) => ({ month: `${2025 - i}-06`, count: 40 }));
const r = rows(months, 5, 100, 3, 52);
const VIEW = 800;

function setup(height = 300, offset = 0, atEnd = false) {
  const scrollTo = vi.fn();
  render(
    <Scrubber
      rows={r}
      months={months}
      height={height}
      offset={offset}
      viewport={VIEW}
      atEnd={atEnd}
      scrollTo={scrollTo}
    />,
  );
  return scrollTo;
}

const labels = () => screen.queryAllByText(/^\d{4}$/);

test("every year gets at least its share, the rest by size (the old homepix's rule)", () => {
  const b = yearBounds([0, 10, 20, 10_000], 10_010, 300, 30);
  const shares = b.slice(1).map((y, i) => y - b[i]!);
  expect(shares.every((s) => s >= 30 - 1e-9)).toBe(true);
  expect(b.at(-1)).toBe(300);
  expect(shares[2]).toBeGreaterThan(150); // the big year takes most of what's left
});

test("positions go to the bar and back", () => {
  const starts = [0, 1000, 5000];
  const b = yearBounds(starts, 6000, 300, 30);
  for (const c of [0, 400, 1000, 4200, 5999])
    expect(fromBar(starts, 6000, b, toBar(starts, 6000, b, c))).toBeCloseTo(c);
});

test("labels never overlap and short lines fill the gaps", () => {
  const b = yearBounds([0, 100, 200], 3000, 400, 30);
  const { labels: shown, ticks } = marks(b, 14);
  for (let i = 1; i < shown.length; i++) expect(shown[i]!.y - shown[i - 1]!.y).toBeGreaterThanOrEqual(18);
  expect(ticks.length).toBeGreaterThan(5);
});

test("all fifteen years are labelled when there's room, newest at the top", () => {
  setup(600);
  expect(labels().map((e) => e.textContent)).toEqual(months.map((m) => m.month.slice(0, 4)));
});

test("the year on screen stands out", () => {
  setup(600, offsetOf(r, "2020-06"));
  expect(screen.getByText("2020")).toHaveClass("is-current");
  expect(screen.getByText("2021")).not.toHaveClass("is-current");
});

test("the bar is as tall as what's on screen", () => {
  setup(600, 0);
  const bar = document.querySelector<HTMLElement>(".hp-scrubber__now")!;
  expect(Number.parseFloat(bar.style.height)).toBeGreaterThan(6);
  expect(Number.parseFloat(bar.style.top)).toBe(0);
});

test("clicking a year goes to its start", () => {
  const scrollTo = setup(600);
  fireEvent.pointerDown(screen.getByText("2018"), { clientY: 0, pointerId: 1 });
  expect(scrollTo).toHaveBeenLastCalledWith(offsetOf(r, "2018-06"));
});

test("dragging follows live and shows the month only while dragging", () => {
  const scrollTo = setup(600);
  const rail = screen.getByRole("slider");
  const starts = months.map((m) => offsetOf(r, m.month));
  const b = yearBounds(starts, totalHeight(r), 600, 30);
  const y = (b[7]! + b[8]!) / 2; // the middle of 2018's share
  fireEvent.pointerMove(rail, { clientY: y, pointerId: 1 });
  expect(screen.queryByText("June 2018")).toBeNull(); // hovering shows no month
  fireEvent.pointerDown(rail, { clientY: y, pointerId: 1 });
  expect(screen.getByText("June 2018")).toBeInTheDocument();
  const target = fromBar(starts, totalHeight(r), b, y) - VIEW / 2;
  expect(scrollTo).toHaveBeenLastCalledWith(Math.max(0, target));
  fireEvent.pointerMove(rail, { clientY: y + 20, pointerId: 1 });
  expect(scrollTo.mock.calls.length).toBeGreaterThanOrEqual(2); // live
  fireEvent.pointerUp(rail, { clientY: y + 20, pointerId: 1 });
  expect(screen.queryByText(/June \d{4}/)).toBeNull();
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

test("at the very end it says the oldest month", () => {
  setup(300, totalHeight(r) - VIEW, true);
  expect(screen.getByRole("slider")).toHaveAttribute("aria-valuetext", "June 2011");
});

test("no tooltips", () => {
  setup();
  expect(document.querySelector("[title]")).toBeNull();
});
