// SPDX-License-Identifier: AGPL-3.0-or-later
// Tiles to tick (the old homepix's face grid, used for faces and for Declutter's photos): a tap ticks or unticks,
// nothing is ticked to start with; a double-click, or a long press on a phone, opens the tile's photo.
import { type ReactNode, useRef } from "react";

const LONG_PRESS = 550; // ms

type Props<T extends { id: number }> = {
  items: T[];
  ticked: Set<number>;
  onToggle: (id: number, shift: boolean) => void;
  onOpen?: (item: T) => void;
  label: (item: T, i: number) => string;
  picture: (item: T) => ReactNode;
  className?: string;
};

export function TickGrid<T extends { id: number }>({
  items,
  ticked,
  onToggle,
  onOpen,
  label,
  picture,
  className,
}: Props<T>) {
  const press = useRef<{ timer: number; opened: boolean } | null>(null);
  const cancel = () => {
    if (press.current) window.clearTimeout(press.current.timer);
  };
  return (
    <div className={className ? `hp-face-grid ${className}` : "hp-face-grid"}>
      {items.map((item, i) => (
        <button
          key={item.id}
          type="button"
          className={ticked.has(item.id) ? "hp-face-tile hp-face-tile--ticked" : "hp-face-tile"}
          aria-label={label(item, i)}
          aria-pressed={ticked.has(item.id)}
          data-tick-id={item.id}
          onClick={(e) => {
            if (press.current?.opened) return; // (a long press opened its photo)
            onToggle(item.id, e.shiftKey);
          }}
          onDoubleClick={() => onOpen?.(item)}
          onPointerDown={(e) => {
            cancel();
            if (e.pointerType !== "touch" || !onOpen) {
              press.current = null;
              return;
            }
            const p = { opened: false, timer: 0 };
            p.timer = window.setTimeout(() => {
              p.opened = true;
              onOpen(item);
            }, LONG_PRESS);
            press.current = p;
          }}
          onPointerUp={cancel}
          onPointerMove={(e) => e.pointerType === "touch" && Math.abs(e.movementY) > 4 && cancel()}
          onPointerCancel={cancel}
          onContextMenu={(e) => press.current && e.preventDefault()} // (a long press on a phone)
        >
          {picture(item)}
          {ticked.has(item.id) && (
            <span className="hp-face-tick" aria-hidden>
              ✓
            </span>
          )}
        </button>
      ))}
    </div>
  );
}

/** Ticking: a set of ids, and a way to tick or untick one. */
export function toggled(set: Set<number>, id: number): Set<number> {
  const next = new Set(set);
  if (next.has(id)) next.delete(id);
  else next.add(id);
  return next;
}
