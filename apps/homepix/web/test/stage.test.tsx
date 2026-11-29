// SPDX-License-Identifier: AGPL-3.0-or-later
import { fireEvent, render, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { Stage } from "../src/viewer/Stage.tsx";

function setup(box = { w: 1000, h: 800 }) {
  const onSwipe = vi.fn();
  const view = render(
    <Stage size={{ w: 4000, h: 3000 }} screen="/s.webp" full="/f.jpg" alt="Photo" box={box} onSwipe={onSwipe} />,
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

test("a trackpad pinch (Ctrl + wheel) zooms once per step, by the wheel's factor", () => {
  const { layer, scale } = setup();
  const start = scale();
  fireEvent.wheel(layer, { deltaY: -100, ctrlKey: true, clientX: 500, clientY: 400 });
  expect(scale() / start).toBeCloseTo(1.2, 3);
});

test("panning keeps a zoom made during the drag", async () => {
  const { layer, scale } = setup();
  await userEvent.keyboard("1");
  const zoomed = scale();
  const opts = { pointerId: 1, pointerType: "mouse", buttons: 1, button: 0 };
  fireEvent.pointerDown(layer, { ...opts, clientX: 500, clientY: 400 });
  fireEvent.pointerMove(layer, { ...opts, clientX: 520, clientY: 400 });
  fireEvent.pointerMove(layer, { ...opts, clientX: 540, clientY: 400 });
  await userEvent.keyboard("+");
  expect(scale()).toBeGreaterThan(zoomed * 1.2);
  fireEvent.pointerMove(layer, { ...opts, clientX: 560, clientY: 400 });
  fireEvent.pointerUp(layer, { ...opts, clientX: 560, clientY: 400 });
  expect(scale()).toBeGreaterThan(zoomed * 1.2);
});

test("a photo shows only once its sharp image has loaded: never a blurry stand-in first", () => {
  const { layer, view } = setup();
  expect(view.container.querySelectorAll("img")).toHaveLength(1);
  expect(layer).toHaveStyle({ visibility: "hidden" });
  fireEvent.load(view.container.querySelector('img[src="/s.webp"]')!);
  expect(layer).toHaveStyle({ visibility: "visible" });
});

test("on a screen bigger than the screen image, the full photo is the first and only one", () => {
  const { view } = setup({ w: 2560, h: 1600 });
  expect(view.container.querySelector('img[src="/s.webp"]')).toBeNull();
  expect(view.container.querySelector('img[src="/f.jpg"]')).not.toBeNull();
});

test("the photo can't be picked up by the browser's own image drag (so a mouse drag pans)", () => {
  const { view } = setup();
  for (const img of view.container.querySelectorAll("img")) expect(img.draggable).toBe(false);
  expect(fireEvent.dragStart(view.container.querySelector(".hp-stage")!)).toBe(false); // default prevented
});

test("zoomed in, the full photo stays out of sight until it's ready; the screen image stays meanwhile", async () => {
  const { layer, view } = setup();
  fireEvent.load(view.container.querySelector('img[src="/s.webp"]')!);
  fireEvent.doubleClick(layer, { clientX: 500, clientY: 400 });
  const fullImg = view.container.querySelector<HTMLImageElement>('img[src="/f.jpg"]')!;
  expect(fullImg).toHaveStyle({ visibility: "hidden" });
  expect(view.container.querySelector('img[src="/s.webp"]')).toBeVisible();
  fireEvent.load(fullImg);
  await waitFor(() => expect(fullImg).toHaveStyle({ visibility: "visible" }));
});

test("an image already loaded (slid in, or loaded ahead) shows at once: no black frame", () => {
  const complete = vi.spyOn(HTMLImageElement.prototype, "complete", "get").mockReturnValue(true);
  const width = vi.spyOn(HTMLImageElement.prototype, "naturalWidth", "get").mockReturnValue(2048);
  const { layer } = setup();
  expect(layer).toHaveStyle({ visibility: "visible" });
  complete.mockRestore();
  width.mockRestore();
});
