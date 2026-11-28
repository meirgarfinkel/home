// SPDX-License-Identifier: AGPL-3.0-or-later
import { fireEvent, render } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { Stage } from "../src/viewer/Stage.tsx";

function setup() {
  const onSwipe = vi.fn();
  const view = render(
    <Stage
      size={{ w: 4000, h: 3000 }}
      thumb="/t.webp"
      screen="/s.webp"
      full="/f.jpg"
      alt="Photo"
      box={{ w: 1000, h: 800 }}
      onSwipe={onSwipe}
    />,
  );
  const layer = view.container.querySelector<HTMLElement>(".hp-stage__layer")!;
  const scale = () => Number(/scale\(([\d.]+)\)/.exec(layer.style.transform)?.[1] ?? "1");
  return { onSwipe, layer, scale, view };
}

test("the wheel zooms and never changes photo", () => {
  const { onSwipe, layer, scale } = setup();
  const start = scale();
  fireEvent.wheel(layer, { deltaY: -100, clientX: 500, clientY: 400 });
  expect(scale()).toBeGreaterThan(start);
  fireEvent.wheel(layer, { deltaY: 300, clientX: 500, clientY: 400 });
  expect(scale()).toBeCloseTo(start); // back to fitted, not smaller
  expect(onSwipe).not.toHaveBeenCalled();
});

test("double-click switches between fitted and 100%", () => {
  const { layer, scale } = setup();
  const fitted = scale();
  fireEvent.doubleClick(layer, { clientX: 500, clientY: 400 });
  expect(scale()).toBeCloseTo(1); // the photo's own pixels
  fireEvent.doubleClick(layer, { clientX: 500, clientY: 400 });
  expect(scale()).toBeCloseTo(fitted);
});

test("+ and − zoom, 0 fits, 1 is 100%", async () => {
  const { scale } = setup();
  const fitted = scale();
  await userEvent.keyboard("+");
  expect(scale()).toBeCloseTo(fitted * 1.25);
  await userEvent.keyboard("1");
  expect(scale()).toBeCloseTo(1);
  await userEvent.keyboard("0");
  expect(scale()).toBeCloseTo(fitted);
  await userEvent.keyboard("-");
  expect(scale()).toBeCloseTo(fitted);
});

test("the full photo is asked for only when zoomed in past the screen image", () => {
  const { layer, view } = setup();
  expect(view.container.querySelector('img[src="/f.jpg"]')).toBeNull();
  fireEvent.doubleClick(layer, { clientX: 500, clientY: 400 });
  expect(view.container.querySelector('img[src="/f.jpg"]')).not.toBeNull();
});
