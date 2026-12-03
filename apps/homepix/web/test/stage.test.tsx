// SPDX-License-Identifier: AGPL-3.0-or-later
import { act, fireEvent, render, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { Stage } from "../src/viewer/Stage.tsx";

function setup(box = { w: 1000, h: 800 }, delay = 0) {
  const onSwipe = vi.fn();
  const onSharp = vi.fn();
  const view = render(
    <Stage
      size={{ w: 4000, h: 3000 }}
      src={(level) => `/s-${level}`}
      preview="/p"
      canFull
      delay={delay}
      alt="Photo"
      box={box}
      onSwipe={onSwipe}
      onSharp={onSharp}
    />,
  );
  const layer = view.container.querySelector<HTMLElement>(".hp-stage__layer")!;
  const scale = () => Number(/scale\(([\d.]+)\)/.exec(layer.style.transform)?.[1] ?? "1");
  const img = (src: string) => view.container.querySelector<HTMLImageElement>(`img[src="${src}"]`);
  return { onSwipe, onSharp, layer, scale, view, img };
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

test("the photo can't be picked up by the browser's own image drag (so a mouse drag pans)", () => {
  const { view } = setup();
  for (const img of view.container.querySelectorAll("img")) expect(img.draggable).toBe(false);
  expect(fireEvent.dragStart(view.container.querySelector(".hp-stage")!)).toBe(false); // default prevented
});

test("an image already loaded (slid in, or loaded ahead) shows at once: no black frame", () => {
  const complete = vi.spyOn(HTMLImageElement.prototype, "complete", "get").mockReturnValue(true);
  const width = vi.spyOn(HTMLImageElement.prototype, "naturalWidth", "get").mockReturnValue(2048);
  const { img } = setup(undefined, 120);
  expect(img("/s-1440")).toHaveStyle({ visibility: "visible" });
  complete.mockRestore();
  width.mockRestore();
});

afterEach(() => vi.useRealTimers());

test("the first sharp image is the size the screen needs, asked for first", () => {
  const { img } = setup(); // 4,000 px fitted in 1,000: ~1,000 px shown → the 1,440 size
  expect(img("/s-1440")).toHaveAttribute("fetchpriority", "high");
  expect(img("/s-2048")).toBeNull();
  expect(img("/s-full")).toBeNull();
});

test("on a 4K screen the full photo is the first sharp image", () => {
  const { img } = setup({ w: 2560, h: 1600 }); // ~2,133 px shown
  expect(img("/s-full")).not.toBeNull();
  expect(img("/s-1440")).toBeNull();
});

test("a sharp image that arrives in time shows directly: the preview never shows", async () => {
  vi.useFakeTimers();
  const { img, onSharp } = setup(undefined, 120);
  fireEvent.load(img("/p")!);
  act(() => vi.advanceTimersByTime(50));
  fireEvent.load(img("/s-1440")!);
  await act(async () => {}); // decoded
  act(() => vi.advanceTimersByTime(200));
  expect(img("/s-1440")).toHaveStyle({ visibility: "visible" });
  expect(img("/p")).toHaveStyle({ visibility: "hidden" });
  expect(onSharp).toHaveBeenCalled();
});

test("a slower sharp image: the preview shows first in the same rectangle, then sharpens in place", async () => {
  vi.useFakeTimers();
  const { img, layer } = setup(undefined, 120);
  const rect = layer.style.cssText;
  fireEvent.load(img("/p")!);
  act(() => vi.advanceTimersByTime(130));
  expect(img("/p")).toHaveStyle({ visibility: "visible" });
  expect(img("/s-1440")).toHaveStyle({ visibility: "hidden" });
  fireEvent.load(img("/s-1440")!);
  await act(async () => {}); // decoded
  expect(img("/s-1440")).toHaveStyle({ visibility: "visible" });
  expect(layer.style.cssText).toBe(rect); // nothing moved or resized
});

test("before anything has arrived, a grey rectangle of the photo's shape shows (after the short wait)", () => {
  vi.useFakeTimers();
  const { view } = setup(undefined, 120);
  expect(view.container.querySelector(".hp-photo.is-grey")).toBeNull();
  act(() => vi.advanceTimersByTime(130));
  expect(view.container.querySelector(".hp-photo.is-grey")).not.toBeNull();
});

test("zooming steps up: the 2,048 size first, the full photo only when that's not enough", async () => {
  const { layer, img } = setup();
  fireEvent.wheel(layer, { deltaY: -330, clientX: 500, clientY: 400 }); // ×1.8: ~1,800 px shown
  expect(img("/s-2048")).not.toBeNull();
  expect(img("/s-full")).toBeNull();
  expect(img("/s-2048")).toHaveStyle({ visibility: "hidden" }); // out of sight until it has arrived
  fireEvent.load(img("/s-2048")!);
  await waitFor(() => expect(img("/s-2048")).toHaveStyle({ visibility: "visible" })); // once decoded
  fireEvent.doubleClick(layer, { clientX: 500, clientY: 400 }); // back to fitted
  fireEvent.doubleClick(layer, { clientX: 500, clientY: 400 }); // 100%: 4,000 px
  expect(img("/s-full")).not.toBeNull();
});

test("blurry to sharp with no black between: the sharp image shows once decoded, over the preview it keeps", async () => {
  vi.useFakeTimers();
  let decoded: () => void = () => {};
  // (jsdom has no decode: this one finishes when the test says)
  HTMLImageElement.prototype.decode = () =>
    new Promise<void>((r) => {
      decoded = r;
    });
  const { img } = setup(undefined, 120);
  fireEvent.load(img("/p")!);
  act(() => vi.advanceTimersByTime(130));
  expect(img("/p")).toHaveStyle({ visibility: "visible" });
  fireEvent.load(img("/s-1440")!); // arrived, but not decoded yet: drawing it now would draw nothing
  await act(async () => {});
  expect(img("/s-1440")).toHaveStyle({ visibility: "hidden" });
  expect(img("/p")).toHaveStyle({ visibility: "visible" });
  await act(async () => decoded());
  expect(img("/s-1440")).toHaveStyle({ visibility: "visible" });
  expect(img("/p")).toHaveStyle({ visibility: "visible" }); // still under it: whatever shows through is the photo
  delete (HTMLImageElement.prototype as { decode?: unknown }).decode;
});

test("the photo's layer is kept ready for moving only while it moves, then drawn afresh at the size it is", () => {
  // (Kept ready all the time, a phone keeps the layer drawn at the biggest size it reached: zoomed in fully and
  // back out, part of the photo stayed black.)
  vi.useFakeTimers();
  try {
    const { layer } = setup();
    expect(layer.style.willChange).toBe("");
    fireEvent.wheel(layer, { deltaY: -100, clientX: 500, clientY: 400 });
    expect(layer.style.willChange).toBe("transform");
    act(() => vi.advanceTimersByTime(400));
    expect(layer.style.willChange).toBe("");
  } finally {
    vi.useRealTimers();
  }
});
