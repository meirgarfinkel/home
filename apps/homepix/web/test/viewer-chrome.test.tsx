// SPDX-License-Identifier: AGPL-3.0-or-later
import { act, fireEvent, render, renderHook, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import type { ItemInfo } from "../src/api.ts";
import { useIdle } from "../src/viewer/useIdle.ts";
import { ViewerChrome } from "../src/viewer/ViewerChrome.tsx";

const info: ItemInfo = {
  id: 8,
  kind: "photo",
  taken: "2026-03-04 14:05:00",
  dateSource: "written in the photo (EXIF)",
  size: "3.2 MB",
  dimensions: [4032, 3024],
  camera: "Pixel 7",
  gps: [31.778, 35.2354],
  library: "Pictures",
  path: "2026/IMG_1204.jpg",
  offline: false,
};

function setup(props: Partial<Parameters<typeof ViewerChrome>[0]> = {}) {
  const calls = { back: vi.fn(), info: vi.fn(), open: vi.fn(), show: vi.fn() };
  const view = render(
    <ViewerChrome
      touch={false}
      idle={false}
      infoOpen={false}
      owner
      info={info}
      onBack={calls.back}
      onToggleInfo={calls.info}
      onOpenElsewhere={calls.open}
      onShowInFolder={calls.show}
      onDelete={() => {}}
      {...props}
    />,
  );
  return { ...calls, view };
}

test("on the computer the bar has exactly Back, Info and the menu", () => {
  setup();
  const bar = screen.getByRole("toolbar", { name: "Photo" });
  expect(
    within(bar)
      .getAllByRole("button")
      .map((b) => b.getAttribute("aria-label")),
  ).toEqual(["Back", "Info", "Menu"]);
});

test("the bar hides when idle, but stays while Info is open", () => {
  const { view } = setup({ idle: true });
  expect(screen.getByRole("toolbar", { name: "Photo" }).closest(".hp-viewer-bar")).toHaveClass("is-hidden");
  view.rerender(
    <ViewerChrome
      touch={false}
      idle
      infoOpen
      owner
      info={info}
      onBack={() => {}}
      onToggleInfo={() => {}}
      onOpenElsewhere={() => {}}
      onShowInFolder={() => {}}
      onDelete={() => {}}
    />,
  );
  expect(screen.getByRole("toolbar", { name: "Photo" }).closest(".hp-viewer-bar")).not.toHaveClass("is-hidden");
});

test("the info panel shows what's known, under the bar", () => {
  setup({ infoOpen: true });
  const panel = screen.getByRole("complementary", { name: "Info" });
  for (const text of [
    "4 March 2026 · 14:05",
    "written in the photo (EXIF)",
    "Pixel 7",
    "4,032 × 3,024 · 3.2 MB",
    "31.778, 35.2354",
    "Pictures · 2026/IMG_1204.jpg",
  ])
    expect(within(panel).getByText(text)).toBeInTheDocument();
  expect(screen.getByRole("toolbar", { name: "Photo" })).toBeInTheDocument();
});

test("Info and I toggle the panel; Back goes back", async () => {
  const calls = setup();
  await userEvent.click(screen.getByRole("button", { name: "Info" }));
  await userEvent.keyboard("i");
  expect(calls.info).toHaveBeenCalledTimes(2);
  await userEvent.click(screen.getByRole("button", { name: "Back" }));
  expect(calls.back).toHaveBeenCalled();
});

test("the menu: Open in another app and Show in folder for the owner, Download for everyone", async () => {
  setup();
  await userEvent.click(screen.getByRole("button", { name: "Menu" }));
  expect(screen.getByRole("menuitem", { name: "Open in another app" })).toBeInTheDocument();
  expect(screen.getByRole("menuitem", { name: "Show in folder" })).toBeInTheDocument();
  expect(screen.getByRole("menuitem", { name: "Download" })).toBeInTheDocument();
});

test("a visitor's menu has Download and Delete (not the computer's own Open and Show)", async () => {
  setup({ owner: false });
  await userEvent.click(screen.getByRole("button", { name: "Menu" }));
  expect(screen.getAllByRole("menuitem").map((m) => m.textContent)).toEqual(["Download", "Delete"]);
});

test("on the phone: a back arrow, Delete along the bottom (Share where it can), no bar; the sheet when opened", () => {
  const { view } = setup({ touch: true });
  expect(screen.getAllByRole("button").map((b) => b.getAttribute("aria-label"))).toEqual(["Back", "Delete"]);
  expect(screen.queryByRole("toolbar")).toBeNull();
  view.rerender(
    <ViewerChrome
      touch
      idle={false}
      infoOpen
      owner
      info={info}
      onBack={() => {}}
      onToggleInfo={() => {}}
      onOpenElsewhere={() => {}}
      onShowInFolder={() => {}}
      onDelete={() => {}}
    />,
  );
  expect(screen.getByRole("complementary", { name: "Info" })).toHaveClass("hp-sheet");
});

test("no tooltips", () => {
  setup({ infoOpen: true });
  expect(document.querySelector("[title]")).toBeNull();
});

test("idle after two seconds without the mouse moving, and back on a move", () => {
  vi.useFakeTimers();
  const { result } = renderHook(() => useIdle(2000));
  expect(result.current).toBe(false);
  act(() => vi.advanceTimersByTime(2100));
  expect(result.current).toBe(true);
  act(() => {
    window.dispatchEvent(new MouseEvent("pointermove"));
  });
  expect(result.current).toBe(false);
  vi.useRealTimers();
});

function phoneSheet() {
  const toggled = vi.fn();
  render(
    <ViewerChrome
      touch
      idle={false}
      infoOpen
      owner
      info={info}
      onBack={() => {}}
      onToggleInfo={toggled}
      onOpenElsewhere={() => {}}
      onShowInFolder={() => {}}
      onDelete={() => {}}
    />,
  );
  return { toggled, sheet: screen.getByRole("complementary", { name: "Info" }) };
}

/** A finger down the sheet as a phone sends it: the browser starts scrolling the sheet (which can scroll), so the
 * pointer events stop with a pointercancel, while the touch events go on to the end. */
function fingerDown(sheet: HTMLElement, from: number, to: number) {
  const at = { pointerId: 1, pointerType: "touch", buttons: 1, button: 0, clientX: 200 };
  fireEvent.pointerDown(sheet, { ...at, clientY: from });
  fireEvent.touchStart(sheet, { touches: [{ clientX: 200, clientY: from }] });
  fireEvent.pointerCancel(sheet, { ...at, clientY: from + 10 });
  for (const y of [from + 20, from + 60, to]) fireEvent.touchMove(sheet, { touches: [{ clientX: 200, clientY: y }] });
  fireEvent.touchEnd(sheet, { touches: [], changedTouches: [{ clientX: 200, clientY: to }] });
}

test("on the phone, a finger down the info sheet puts it away (though the browser took the pointer to scroll)", () => {
  const { toggled, sheet } = phoneSheet();
  fingerDown(sheet, 700, 840);
  expect(toggled).toHaveBeenCalledTimes(1);
});

test("on the phone, a finger down the sheet that's scrolled down scrolls it back up, and only that", () => {
  const { toggled, sheet } = phoneSheet();
  Object.defineProperty(sheet, "scrollTop", { value: 120, configurable: true });
  fingerDown(sheet, 700, 840);
  expect(toggled).not.toHaveBeenCalled();
});

test("on the phone, a finger whose pointer events also reach the end puts the sheet away once", () => {
  const { toggled, sheet } = phoneSheet();
  const at = { pointerId: 1, pointerType: "touch", buttons: 1, button: 0, clientX: 200 };
  fireEvent.pointerDown(sheet, { ...at, clientY: 700 });
  fireEvent.touchStart(sheet, { touches: [{ clientX: 200, clientY: 700 }] });
  for (const y of [720, 760, 800, 840]) {
    fireEvent.pointerMove(sheet, { ...at, clientY: y });
    fireEvent.touchMove(sheet, { touches: [{ clientX: 200, clientY: y }] });
  }
  fireEvent.pointerUp(sheet, { ...at, clientY: 840 });
  fireEvent.touchEnd(sheet, { touches: [], changedTouches: [{ clientX: 200, clientY: 840 }] });
  expect(toggled).toHaveBeenCalledTimes(1);
});

test("a mouse dragged down the sheet puts it away too (a touch screen with a mouse)", () => {
  const { toggled, sheet } = phoneSheet();
  const at = { pointerId: 1, pointerType: "mouse", buttons: 1, button: 0, clientX: 200 };
  fireEvent.pointerDown(sheet, { ...at, clientY: 700 });
  for (const y of [720, 760, 800, 840]) fireEvent.pointerMove(sheet, { ...at, clientY: y });
  fireEvent.pointerUp(sheet, { ...at, clientY: 840 });
  expect(toggled).toHaveBeenCalledTimes(1);
});

test("the day it was taken is at the top as plain text, on the computer and the phone", () => {
  const { view } = setup();
  expect(screen.getByText("Mar 4, 2026")).toHaveClass("hp-viewer-day");
  view.rerender(
    <ViewerChrome
      touch
      idle={false}
      infoOpen={false}
      owner
      info={{ ...info, taken: null }}
      onBack={() => {}}
      onToggleInfo={() => {}}
      onOpenElsewhere={() => {}}
      onShowInFolder={() => {}}
      onDelete={() => {}}
    />,
  );
  expect(screen.getByText("No date")).toHaveClass("hp-viewer-day");
});

test("on the computer the day fades with the bar", () => {
  setup({ idle: true });
  expect(screen.getByText("Mar 4, 2026")).toHaveClass("is-hidden");
});

test("Share comes first in the menu where the phone can share, and opens the phone's share menu", async () => {
  const bridge = { share: vi.fn() };
  (window as unknown as { HomePixApp?: typeof bridge }).HomePixApp = bridge;
  try {
    setup({ owner: false });
    await userEvent.click(screen.getByRole("button", { name: "Menu" }));
    expect(screen.getAllByRole("menuitem").map((m) => m.textContent)).toEqual(["Share", "Download", "Delete"]);
    await userEvent.click(screen.getByRole("menuitem", { name: "Share" }));
    expect(bridge.share).toHaveBeenCalledWith("8");
  } finally {
    delete (window as unknown as { HomePixApp?: unknown }).HomePixApp;
  }
});

test("a share that fails says so", async () => {
  vi.stubGlobal("navigator", { ...navigator, canShare: () => true, share: vi.fn() });
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response("no", { status: 500 })),
  );
  try {
    setup({ owner: false });
    await userEvent.click(screen.getByRole("button", { name: "Menu" }));
    await userEvent.click(screen.getByRole("menuitem", { name: "Share" }));
    expect(await screen.findByText("Couldn't share this photo.")).toBeInTheDocument();
  } finally {
    vi.unstubAllGlobals();
  }
});

test("a share the browser wants tapped again shows Share now, which shares it", async () => {
  const shared = vi.fn().mockRejectedValueOnce(new DOMException("tap", "NotAllowedError")).mockResolvedValue(undefined);
  vi.stubGlobal("navigator", { ...navigator, canShare: () => true, share: shared });
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(new Blob(["x"]), { headers: { "Content-Type": "image/jpeg" } })),
  );
  try {
    setup({ owner: false });
    await userEvent.click(screen.getByRole("button", { name: "Menu" }));
    await userEvent.click(screen.getByRole("menuitem", { name: "Share" }));
    await userEvent.click(await screen.findByRole("button", { name: "Share now" }));
    expect(shared).toHaveBeenCalledTimes(2);
    await vi.waitFor(() => expect(screen.queryByRole("button", { name: "Share now" })).toBeNull());
  } finally {
    vi.unstubAllGlobals();
  }
});

test("on a phone, Share and Delete are icons in a row along the bottom, with no words shown (the owner's choice)", async () => {
  const bridge = { share: vi.fn() };
  (window as unknown as { HomePixApp?: unknown }).HomePixApp = bridge;
  const onDelete = vi.fn();
  try {
    const { view } = setup({ touch: true, owner: false, onDelete });
    const row = view.container.querySelector(".hp-viewer-actions")!;
    expect(row).not.toBeNull();
    expect(row.textContent).toBe("");
    await userEvent.click(screen.getByRole("button", { name: "Share" }));
    expect(bridge.share).toHaveBeenCalledWith(String(info.id));
    await userEvent.click(screen.getByRole("button", { name: "Delete" }));
    expect(onDelete).toHaveBeenCalled();
    expect(row.querySelector("[title]")).toBeNull(); // (no hover tooltips)
  } finally {
    delete (window as unknown as { HomePixApp?: unknown }).HomePixApp;
  }
});

test("on a phone without a way to share, the row has only Delete", () => {
  setup({ touch: true });
  expect(screen.queryByRole("button", { name: "Share" })).toBeNull();
  expect(screen.getByRole("button", { name: "Delete" })).toBeTruthy();
});

test("on a phone, the row steps aside while the info is up", () => {
  const { view } = setup({ touch: true, infoOpen: true });
  expect(view.container.querySelector(".hp-viewer-actions")).toBeNull();
});

test("Rotate is in the photo's menu when the photo can be turned, and turns it", async () => {
  const onRotate = vi.fn();
  setup({ info: { ...info, canRotate: true }, onRotate });
  await userEvent.click(screen.getByRole("button", { name: "Menu" }));
  await userEvent.click(screen.getByRole("menuitem", { name: "Rotate" }));
  expect(onRotate).toHaveBeenCalled();
});

test("no Rotate for one that can't be turned (a video)", async () => {
  setup({ info: { ...info, canRotate: false }, onRotate: () => {} });
  await userEvent.click(screen.getByRole("button", { name: "Menu" }));
  expect(screen.queryByRole("menuitem", { name: "Rotate" })).toBeNull();
});

test("on a phone, Rotate is a button in the row along the bottom", async () => {
  const onRotate = vi.fn();
  setup({ touch: true, info: { ...info, canRotate: true }, onRotate });
  await userEvent.click(screen.getByRole("button", { name: "Rotate" }));
  expect(onRotate).toHaveBeenCalled();
});

test("in a phone's browser, Share says Getting the photo… at once, until the share menu opens", async () => {
  let release: (r: Response) => void = () => {};
  vi.stubGlobal("navigator", { ...navigator, canShare: () => true, share: vi.fn(async () => {}) });
  vi.stubGlobal(
    "fetch",
    vi.fn(() => new Promise<Response>((r) => (release = r))),
  );
  try {
    setup({ touch: true });
    await userEvent.click(screen.getByRole("button", { name: "Share" }));
    expect(screen.getByRole("status")).toHaveTextContent("Getting the photo…");
    await act(async () => release(new Response(new Blob(["jpg"], { type: "image/jpeg" }))));
    expect(screen.queryByText("Getting the photo…")).toBeNull();
  } finally {
    vi.unstubAllGlobals();
  }
});

test("the day at the top shows with the info closed, and not while the info (which has it) is open", () => {
  const { view } = setup();
  expect(screen.getByText("Mar 4, 2026")).toBeInTheDocument();
  view.rerender(
    <ViewerChrome
      touch={false}
      idle={false}
      infoOpen
      owner
      info={info}
      onBack={() => {}}
      onToggleInfo={() => {}}
      onOpenElsewhere={() => {}}
      onShowInFolder={() => {}}
      onDelete={() => {}}
    />,
  );
  expect(screen.queryByText("Mar 4, 2026")).toBeNull();
});

test("on a phone the day at the top goes too while the info sheet is up", () => {
  setup({ touch: true, infoOpen: true });
  expect(screen.getByRole("complementary", { name: "Info" })).toBeInTheDocument();
  expect(screen.queryByText("Mar 4, 2026")).toBeNull();
});
