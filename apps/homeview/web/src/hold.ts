// SPDX-License-Identifier: AGPL-3.0-or-later
// Pan and tilt while held: the first push sends move, the same direction is sent again every few hundred ms while
// it's held (the server stops the camera if these stop coming), and letting go sends stop.
import type { Direction } from "./api.ts";

export const REPEAT_MS = 400;

export type HoldApi = {
  move: (direction: Direction) => Promise<unknown>;
  stop: () => Promise<unknown>;
  onProblem?: (message: string) => void;
};

export class Holder {
  private direction: Direction | null = null;
  private timer: ReturnType<typeof setInterval> | undefined;

  constructor(private readonly api: HoldApi) {}

  get holding(): Direction | null {
    return this.direction;
  }

  push(direction: Direction): void {
    if (this.direction === direction) return;
    this.direction = direction;
    clearInterval(this.timer);
    this.send(direction);
    this.timer = setInterval(() => this.send(direction), REPEAT_MS);
  }

  release(): void {
    if (this.direction === null) return;
    this.direction = null;
    clearInterval(this.timer);
    this.api
      .stop()
      .catch((e: unknown) => this.api.onProblem?.(e instanceof Error ? e.message : "The camera didn't stop."));
  }

  private send(direction: Direction): void {
    this.api.move(direction).catch((e: unknown) => {
      if (this.direction !== direction) return;
      this.release();
      this.api.onProblem?.(e instanceof Error ? e.message : "The camera didn't move.");
    });
  }
}

/** The joystick's direction for a push of (dx, dy) from its middle, in a base of `radius`; null near the middle. */
export function directionOf(dx: number, dy: number, radius: number): Direction | null {
  if (Math.hypot(dx, dy) < radius * 0.3) return null;
  if (Math.abs(dx) > Math.abs(dy)) return dx > 0 ? "right" : "left";
  return dy > 0 ? "down" : "up";
}

export const ARROW_KEYS: Record<string, Direction> = {
  ArrowUp: "up",
  ArrowDown: "down",
  ArrowLeft: "left",
  ArrowRight: "right",
};
