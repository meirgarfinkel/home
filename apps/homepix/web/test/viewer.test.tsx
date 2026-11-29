// SPDX-License-Identifier: AGPL-3.0-or-later
import { render } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { ViewerKeys } from "../src/viewer/Viewer.tsx";

const place = (id: number) => ({ id, month: "2026-03" });

function setup(kind: "p" | "v" = "p") {
  const go = vi.fn();
  const close = vi.fn();
  const places = () => ({
    current: { ...place(2), kind, fingerprint: "f", shape: [4, 3] as [number, number] },
    prev: place(1),
    next: place(3),
    first: place(0),
    last: place(9),
  });
  render(<ViewerKeys places={places} onGo={go} onClose={close} />);
  return { go, close };
}

test.each([
  ["{ArrowRight}", 3],
  ["{PageDown}", 3],
  [" ", 3],
  ["{ArrowLeft}", 1],
  ["{PageUp}", 1],
  ["{Home}", 0],
  ["{End}", 9],
])("%s goes where it should", async (key, id) => {
  const { go } = setup();
  await userEvent.keyboard(key);
  expect(go).toHaveBeenLastCalledWith(place(id));
});

test("Space on a video doesn't change item (it plays and pauses)", async () => {
  const { go } = setup("v");
  await userEvent.keyboard(" ");
  expect(go).not.toHaveBeenCalled();
});

test("Escape closes", async () => {
  const { close } = setup();
  await userEvent.keyboard("{Escape}");
  expect(close).toHaveBeenCalled();
});

test("End pressed before the last month has loaded still goes there, once it has", async () => {
  vi.useFakeTimers();
  const go = vi.fn();
  let last: { id: number; month: string } | null = null; // not loaded yet
  const places = () => ({
    current: { ...place(2), kind: "p", fingerprint: "f", shape: [4, 3] as [number, number] },
    prev: place(1),
    next: place(3),
    first: place(0),
    last,
  });
  render(<ViewerKeys places={places} onGo={go} onClose={() => {}} />);
  window.dispatchEvent(new KeyboardEvent("keydown", { key: "End" }));
  expect(go).not.toHaveBeenCalled();
  last = { id: 99, month: "2011-04" }; // the month arrives
  vi.advanceTimersByTime(300);
  expect(go).toHaveBeenCalledWith({ id: 99, month: "2011-04" });
  vi.useRealTimers();
});

test("a focused slider (a video's seek bar) keeps its arrow keys", async () => {
  const { go } = setup("v");
  const slider = document.createElement("input");
  slider.setAttribute("role", "slider");
  document.body.append(slider);
  slider.focus();
  await userEvent.keyboard("{ArrowRight}");
  expect(go).not.toHaveBeenCalled();
  slider.remove();
});
