// SPDX-License-Identifier: AGPL-3.0-or-later
// The joystick (the owner's choice): small, in a corner of the picture, only for a camera that moves. Held, the
// camera moves that way; let go, it stops. The knob follows the finger within the base and springs back.
import { buzz } from "@home/design";
import { type PointerEvent, useRef, useState } from "react";
import type { Direction } from "./api.ts";
import { directionOf } from "./hold.ts";

const SIZE = 112;
const RADIUS = SIZE / 2;
const KNOB_TRAVEL = RADIUS - 22;

export function Joystick({ onPush, onRelease }: { onPush: (d: Direction) => void; onRelease: () => void }) {
  const [knob, setKnob] = useState({ x: 0, y: 0 });
  const [active, setActive] = useState<Direction | null>(null);
  const base = useRef<HTMLDivElement>(null);
  const held = useRef(false);

  function at(e: PointerEvent<HTMLDivElement>) {
    const box = base.current?.getBoundingClientRect();
    if (!box) return;
    const dx = e.clientX - (box.left + box.width / 2);
    const dy = e.clientY - (box.top + box.height / 2);
    const len = Math.hypot(dx, dy) || 1;
    const k = Math.min(1, KNOB_TRAVEL / len);
    setKnob({ x: dx * k, y: dy * k });
    const d = directionOf(dx, dy, RADIUS);
    if (d && d !== active) {
      buzz();
      onPush(d);
    }
    if (!d && active) onRelease();
    setActive(d);
  }

  function end() {
    if (!held.current) return;
    held.current = false;
    setKnob({ x: 0, y: 0 });
    setActive(null);
    onRelease();
  }

  return (
    // biome-ignore lint/a11y/useSemanticElements: a touch pad, not a form's fieldset
    <div
      ref={base}
      className="hv-joystick"
      role="group"
      aria-label="Move the camera: hold and push, or use the arrow keys"
      data-active={active ?? undefined}
      style={{ width: SIZE, height: SIZE }}
      onPointerDown={(e) => {
        held.current = true;
        e.currentTarget.setPointerCapture(e.pointerId);
        at(e);
      }}
      onPointerMove={(e) => held.current && at(e)}
      onPointerUp={end}
      onPointerCancel={end}
      onLostPointerCapture={end}
    >
      {(["up", "right", "down", "left"] as const).map((d) => (
        <span key={d} className={`hv-joystick-mark hv-joystick-${d}`} aria-hidden="true" />
      ))}
      <span className="hv-joystick-knob" style={{ transform: `translate(${knob.x}px, ${knob.y}px)` }} />
    </div>
  );
}
