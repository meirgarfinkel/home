// SPDX-License-Identifier: AGPL-3.0-or-later
// On touch screens: no scrubber strip; a small oval handle shows while scrolling and fades after; dragging it
// follows live, with only the month shown beside the finger while dragging (no column of years).
import { act, fireEvent, render, screen } from "@testing-library/react";
import { vi } from "vitest";
import { FastScroll } from "../src/timeline/FastScroll.tsx";
import { offsetOf, rows } from "../src/timeline/layout.ts";

const months = Array.from({ length: 15 }, (_, i) => ({ month: `${2025 - i}-06`, count: 40 }));
const r = rows(months, 3, 120, 3, 52);

function setup(offset = 0) {
  const scrollTo = vi.fn();
  const props = { rows: r, months, height: 700, viewport: 700, atEnd: false, scrollTo };
  const view = render(<FastScroll {...props} offset={offset} />);
  return { scrollTo, rerender: (o: number) => view.rerender(<FastScroll {...props} offset={o} />) };
}

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

const handle = () => screen.getByRole("slider", { name: "Jump to a date" });

test("the handle is hidden until you scroll, then fades after you stop", () => {
  const { rerender } = setup(0);
  expect(handle()).not.toHaveClass("is-shown");
  rerender(500);
  expect(handle()).toHaveClass("is-shown");
  act(() => vi.advanceTimersByTime(2000));
  expect(handle()).not.toHaveClass("is-shown");
});

test("no years are shown until you drag the handle", () => {
  setup();
  expect(screen.queryAllByText(/^\d{4}$/)).toHaveLength(0);
});

test("dragging the handle follows live and shows only the month", () => {
  const { scrollTo, rerender } = setup(0);
  rerender(10);
  fireEvent.pointerDown(handle(), { clientY: 20, pointerId: 1 });
  fireEvent.pointerMove(handle(), { clientY: 350, pointerId: 1 });
  expect(scrollTo).toHaveBeenCalled();
  expect(
    screen.getByText(/^(January|February|March|April|May|June|July|August|September|October|November|December) \d{4}$/),
  ).toBeInTheDocument();
  expect(screen.queryAllByText(/^\d{4}$/)).toHaveLength(0); // no column of years
  fireEvent.pointerUp(handle(), { clientY: 350, pointerId: 1 });
  expect(screen.queryByText(/^\w+ \d{4}$/)).toBeNull();
});

test("it tells screen readers where you are", () => {
  setup(offsetOf(r, "2020-06"));
  expect(handle()).toHaveAttribute("aria-valuetext", "June 2020");
});
