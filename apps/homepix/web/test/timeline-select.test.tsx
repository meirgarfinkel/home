// SPDX-License-Identifier: AGPL-3.0-or-later
// Selecting in the timeline (the multi-select design, choice A): a click opens; Ctrl-click, Shift-click and a long
// press on a phone select; once anything is selected a plain click adds or removes.
import { act, fireEvent, render, screen } from "@testing-library/react";
import { vi } from "vitest";
import { SelectionProvider, useSelection } from "../src/timeline/selection.tsx";
import { TimelineView } from "../src/timeline/Timeline.tsx";
import { useTimeline } from "../src/timeline/useTimeline.ts";
import { mockApi } from "./fetch.ts";

const thumbs = { format: "webp", sizes: [256, 640] };
const idle = { state: "idle", done: 0, total: 0, scanning: null, offline: [], unreadable: 0, message: null };
const fp = (i: number) => i.toString(16).padStart(40, "0");
const month = (ids: number[]) => ({
  ids,
  kinds: "p".repeat(ids.length),
  durations: {},
  fingerprints: ids.map(fp),
});

function Count() {
  const { picked } = useSelection();
  return <output aria-label="picked">{[...picked.keys()].join(",")}</output>;
}

function View({ onOpen }: { onOpen: (p: { id: number; month: string }) => void }) {
  const timeline = useTimeline();
  return <TimelineView me={{ kind: "owner" }} cols={3} timeline={timeline} onOpen={onOpen} />;
}

async function setup() {
  mockApi({
    "/api/timeline": {
      months: [
        { month: "2026-03", count: 4 },
        { month: "2026-02", count: 2 },
      ],
      status: idle,
      thumbs,
    },
    "/api/timeline/2026-03": month([1, 2, 3, 4]),
    "/api/timeline/2026-02": month([5, 6]),
  });
  const onOpen = vi.fn();
  render(
    <SelectionProvider>
      <View onOpen={onOpen} />
      <Count />
    </SelectionProvider>,
  );
  await screen.findAllByRole("img");
  const tile = (id: number) => document.querySelector<HTMLElement>(`.hp-tile[data-id="${id}"]`)!;
  const picked = () => screen.getByLabelText("picked").textContent;
  return { onOpen, tile, picked };
}

afterEach(() => vi.unstubAllGlobals());

test("a plain click opens the photo while nothing is selected", async () => {
  const { onOpen, tile, picked } = await setup();
  fireEvent.click(tile(2));
  expect(onOpen).toHaveBeenCalledWith({ id: 2, month: "2026-03" });
  expect(picked()).toBe("");
});

test("Ctrl-click selects without opening; then a plain click adds or removes", async () => {
  const { onOpen, tile, picked } = await setup();
  fireEvent.click(tile(2), { ctrlKey: true });
  expect(picked()).toBe("2");
  expect(tile(2)).toHaveClass("is-picked");
  fireEvent.click(tile(5));
  expect(picked()).toBe("2,5");
  fireEvent.click(tile(2));
  expect(picked()).toBe("5");
  expect(onOpen).not.toHaveBeenCalled();
  fireEvent.click(tile(5)); // the last one off: clicks open again
  fireEvent.click(tile(3));
  expect(onOpen).toHaveBeenCalledWith({ id: 3, month: "2026-03" });
});

test("⌘-click selects too (a Mac)", async () => {
  const { tile, picked } = await setup();
  fireEvent.click(tile(4), { metaKey: true });
  expect(picked()).toBe("4");
});

test("Shift-click selects from the last one clicked, across months", async () => {
  const { tile, picked } = await setup();
  fireEvent.click(tile(3), { ctrlKey: true });
  fireEvent.click(tile(5), { shiftKey: true });
  expect(picked()).toBe("3,4,5");
});

test("on a phone a long press selects (with a buzz), and the tap that ends it doesn't open", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  const vibrate = vi.fn();
  vi.stubGlobal("navigator", { ...navigator, vibrate });
  try {
    const { onOpen, tile, picked } = await setup();
    fireEvent.pointerDown(tile(1), { pointerType: "touch", pointerId: 1 });
    act(() => vi.advanceTimersByTime(600));
    fireEvent.pointerUp(tile(1), { pointerType: "touch", pointerId: 1 });
    fireEvent.click(tile(1));
    expect(picked()).toBe("1");
    expect(vibrate).toHaveBeenCalled();
    expect(onOpen).not.toHaveBeenCalled();
    fireEvent.click(tile(2)); // a tap now adds
    expect(picked()).toBe("1,2");
  } finally {
    vi.useRealTimers();
  }
});

test("a mouse drag sweeps a box: the tiles it touches are selected, and nothing opens", async () => {
  const { onOpen, tile, picked } = await setup();
  const grid = document.querySelector<HTMLElement>(".hp-grid")!;
  const mouse = { pointerType: "mouse", button: 0, buttons: 1, pointerId: 1 };
  // (in the test the grid is the window's width, 1,024 px: 3 tiles of ~339 px; March's first row from y 52)
  fireEvent.pointerDown(tile(1), { ...mouse, clientX: 10, clientY: 60 });
  fireEvent.pointerMove(grid, { ...mouse, clientX: 400, clientY: 70 });
  fireEvent.pointerUp(grid, { ...mouse, clientX: 400, clientY: 70 });
  fireEvent.click(tile(1));
  expect(picked()).toBe("1,2");
  expect(onOpen).not.toHaveBeenCalled();
});

test("Shift-click with nothing selected selects that one (it doesn't open)", async () => {
  const { onOpen, tile, picked } = await setup();
  fireEvent.click(tile(3), { shiftKey: true });
  expect(picked()).toBe("3");
  expect(onOpen).not.toHaveBeenCalled();
});

test("a long press the browser ends without a click: the next tap still counts", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  try {
    const { tile, picked } = await setup();
    fireEvent.pointerDown(tile(1), { pointerType: "touch", pointerId: 1 });
    act(() => vi.advanceTimersByTime(600));
    fireEvent.pointerUp(tile(1), { pointerType: "touch", pointerId: 1 }); // (no click came)
    expect(picked()).toBe("1");
    fireEvent.pointerDown(tile(1), { pointerType: "touch", pointerId: 1 });
    fireEvent.pointerUp(tile(1), { pointerType: "touch", pointerId: 1 });
    fireEvent.click(tile(1));
    expect(picked()).toBe("");
  } finally {
    vi.useRealTimers();
  }
});
