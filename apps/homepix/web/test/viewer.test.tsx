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
