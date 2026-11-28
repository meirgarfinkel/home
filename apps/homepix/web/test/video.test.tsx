// SPDX-License-Identifier: AGPL-3.0-or-later
import { act, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { VideoPlayer } from "../src/viewer/VideoPlayer.tsx";

beforeEach(() => {
  let paused = true;
  Object.defineProperty(HTMLMediaElement.prototype, "paused", { configurable: true, get: () => paused });
  HTMLMediaElement.prototype.play = vi.fn(async function (this: HTMLMediaElement) {
    paused = false;
    this.dispatchEvent(new Event("play"));
  });
  HTMLMediaElement.prototype.pause = vi.fn(function (this: HTMLMediaElement) {
    paused = true;
    this.dispatchEvent(new Event("pause"));
  });
});

function setup(props: Partial<Parameters<typeof VideoPlayer>[0]> = {}) {
  const open = vi.fn();
  const view = render(
    <VideoPlayer src="/media/5/video" poster="/p.webp" owner idle={false} onOpenElsewhere={open} {...props} />,
  );
  const video = view.container.querySelector("video")!;
  Object.defineProperty(video, "duration", { configurable: true, value: 56 });
  return { open, video, view };
}

test("it plays when shown", () => {
  setup();
  expect(HTMLMediaElement.prototype.play).toHaveBeenCalled();
});

test("Space and Enter each play and pause", async () => {
  const { video } = setup();
  expect(video.paused).toBe(false);
  await userEvent.keyboard(" ");
  expect(video.paused).toBe(true);
  await userEvent.keyboard("{Enter}");
  expect(video.paused).toBe(false);
});

test("J and L jump 10 seconds, within the video", async () => {
  const { video } = setup();
  video.currentTime = 5;
  await userEvent.keyboard("l");
  expect(video.currentTime).toBe(15);
  await userEvent.keyboard("j");
  await userEvent.keyboard("j");
  expect(video.currentTime).toBe(0);
});

test("M turns the sound off and on", async () => {
  const { video } = setup();
  await userEvent.keyboard("m");
  expect(video.muted).toBe(true);
  await userEvent.keyboard("m");
  expect(video.muted).toBe(false);
});

test("the time shows as text", async () => {
  const { video } = setup();
  video.currentTime = 21;
  await act(async () => {
    fireEvent.timeUpdate(video);
  });
  expect(screen.getByText("0:21 / 0:56")).toBeInTheDocument();
});

test("a video the browser can't play says so, and the owner can open it elsewhere", async () => {
  const { video, open } = setup();
  await act(async () => {
    fireEvent.error(video);
  });
  expect(screen.getByText("This video can't play in this browser.")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Open in another app" }));
  expect(open).toHaveBeenCalled();
});

test("a visitor isn't offered to open it on the other computer", async () => {
  const { video } = setup({ owner: false });
  await act(async () => {
    fireEvent.error(video);
  });
  expect(screen.queryByRole("button", { name: "Open in another app" })).toBeNull();
});

test("the controls hide when idle, while it plays", () => {
  const { view } = setup({ idle: true });
  expect(view.container.querySelector(".hp-video__controls")).toHaveClass("is-hidden");
});
