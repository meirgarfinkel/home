// SPDX-License-Identifier: AGPL-3.0-or-later
import { render } from "@testing-library/react";
import { vi } from "vitest";
import { Stage } from "../src/viewer/Stage.tsx";

test("a tap on something drawn over the photo reaches it, though the drag holds the pointer", async () => {
  const onPick = vi.fn();
  const onTap = vi.fn();
  const view = render(
    <Stage
      size={{ w: 4000, h: 3000 }}
      src={(l) => `/s-${l}`}
      canFull
      alt="Photo"
      box={{ w: 400, h: 300 }}
      onSwipe={() => {}}
      onTap={onTap}
      overlay={
        <button type="button" data-stage-tap onClick={onPick}>
          Ann
        </button>
      }
    />,
  );
  const stage = view.container.querySelector<HTMLElement>(".hp-stage")!;
  const box = view.getByRole("button", { name: "Ann" });
  document.elementFromPoint = () => box; // (jsdom has no layout to find it by)
  // (as with the pointer held: the up lands on the stage, not the box)
  const at = { clientX: 100, clientY: 100, pointerId: 1, buttons: 1, isPrimary: true };
  stage.dispatchEvent(new PointerEvent("pointerdown", { ...at, bubbles: true }));
  stage.dispatchEvent(new PointerEvent("pointerup", { ...at, buttons: 0, bubbles: true }));
  await new Promise((r) => setTimeout(r, 10));
  expect(onPick).toHaveBeenCalledTimes(1);
  expect(onTap).not.toHaveBeenCalled();
  // biome-ignore lint/suspicious/noExplicitAny: jsdom's document had none
  delete (document as any).elementFromPoint;
});
