// SPDX-License-Identifier: AGPL-3.0-or-later
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import type { IndexStatus } from "../src/api.ts";
import { AppMenu } from "../src/timeline/AppMenu.tsx";

const idle: IndexStatus = {
  state: "idle",
  done: 0,
  total: 0,
  scanning: null,
  offline: [],
  unreadable: 0,
  message: null,
};
const win = window as unknown as { HomePixApp?: { share?: () => void; settings?: () => void } };

afterEach(() => {
  delete win.HomePixApp;
});

test("in the HomePix app, ☰ has the app's own settings (sending from this phone), which the app opens", async () => {
  win.HomePixApp = { share: vi.fn(), settings: vi.fn() };
  render(<AppMenu status={idle} owner={false} onSettings={() => {}} onPhone={() => {}} />);
  await userEvent.click(screen.getByRole("button", { name: "Menu" }));
  await userEvent.click(screen.getByRole("menuitem", { name: "Sending from this phone" }));
  expect(win.HomePixApp.settings).toHaveBeenCalled();
});

test("in a browser there's no such item", async () => {
  render(<AppMenu status={idle} owner={false} onSettings={() => {}} onPhone={() => {}} />);
  await userEvent.click(screen.getByRole("button", { name: "Menu" }));
  expect(screen.queryByRole("menuitem", { name: "Sending from this phone" })).toBeNull();
});

const open = async () => {
  await userEvent.click(screen.getByRole("button", { name: "Menu" }));
  return screen.getByRole("menu");
};
const rows = () =>
  screen.getAllByRole("menuitem").map((i) => i.getAttribute("aria-label") ?? i.firstChild?.textContent);

test("☰: places first, then Undo with what it takes back, a line between them; what's going on is plain text", async () => {
  render(
    <AppMenu
      status={{ ...idle, offline: [{ label: "Backup", count: 1204 }] as IndexStatus["offline"] }}
      owner
      change={{ summary: "Deleted IMG_8.jpg", state: "done", canUndo: true, canRedo: false, undo: "Deleted IMG_8.jpg" }}
      onSettings={() => {}}
      onPhone={() => {}}
      onPeople={() => {}}
      onUndo={() => {}}
    />,
  );
  await open();
  expect(rows()).toEqual(["People", "Settings", "Use on your phone", "Undo"]);
  expect(screen.getByRole("menuitem", { name: "Undo" })).toHaveAccessibleDescription("Deleted IMG_8.jpg");
  expect(screen.getAllByRole("separator")).toHaveLength(1);
  const line = screen.getByText("Backup is unplugged (1,204 photos)");
  expect(line.closest("[role=menuitem]")).toBeNull();
  expect(screen.queryByRole("menuitem", { name: /Deleted|unplugged|Up to date/ })).toBeNull();
});

test("☰: Undo and Redo each say what they take back, which after an Undo isn't the last change", async () => {
  render(
    <AppMenu
      status={idle}
      owner={false}
      change={{
        summary: "Undo: Deleted IMG_8.jpg",
        state: "done",
        canUndo: true,
        canRedo: true,
        undo: "Deleted IMG_7.jpg",
        redo: "Deleted IMG_8.jpg",
      }}
      onSettings={() => {}}
      onPhone={() => {}}
      onRedo={() => {}}
    />,
  );
  await open();
  expect(screen.getByRole("menuitem", { name: "Redo" })).toHaveAccessibleDescription("Deleted IMG_8.jpg");
  expect(screen.getByRole("menuitem", { name: "Undo" })).toHaveAccessibleDescription("Deleted IMG_7.jpg");
  expect(screen.getByText("Up to date")).toBeInTheDocument();
});

test("☰: a change under way, or one that couldn't be done, is a line of text, not a row", async () => {
  const { rerender } = render(
    <AppMenu
      status={idle}
      owner={false}
      change={{ summary: "Deleted IMG_8.jpg", state: "running", canUndo: false, canRedo: false }}
      onSettings={() => {}}
      onPhone={() => {}}
    />,
  );
  await open();
  expect(screen.getByText("Deleted IMG_8.jpg…").closest("[role=menuitem]")).toBeNull();
  rerender(
    <AppMenu
      status={idle}
      owner={false}
      change={{ summary: "Couldn't delete IMG_8.jpg: gone", state: "done", canUndo: false, canRedo: false }}
      onSettings={() => {}}
      onPhone={() => {}}
    />,
  );
  expect(screen.getByText("Couldn't delete IMG_8.jpg: gone").closest("[role=menuitem]")).toBeNull();
  expect(rows()).toEqual(["Settings"]);
});

test("☰: indexing reads plainly", async () => {
  render(
    <AppMenu
      status={{ ...idle, state: "indexing", done: 1204, total: 60615 }}
      owner={false}
      onSettings={() => {}}
      onPhone={() => {}}
    />,
  );
  await open();
  expect(screen.getByText("Adding photos: 1,204 of 60,615")).toBeInTheDocument();
});

test("the menu has Duplicates after People", async () => {
  const onDuplicates = vi.fn();
  render(
    <AppMenu
      status={idle}
      owner
      onSettings={() => {}}
      onPhone={() => {}}
      onPeople={() => {}}
      onDuplicates={onDuplicates}
    />,
  );
  const menu = await open();
  const names = within(menu)
    .getAllByRole("menuitem")
    .map((m) => m.textContent);
  expect(names.slice(0, 2)).toEqual(["People", "Duplicates"]);
  await userEvent.click(screen.getByRole("menuitem", { name: "Duplicates" }));
  expect(onDuplicates).toHaveBeenCalled();
});

test("the menu has Declutter after Duplicates", async () => {
  const onDeclutter = vi.fn();
  render(
    <AppMenu
      status={idle}
      owner
      onSettings={() => {}}
      onPhone={() => {}}
      onPeople={() => {}}
      onDuplicates={() => {}}
      onDeclutter={onDeclutter}
    />,
  );
  const menu = await open();
  const names = within(menu)
    .getAllByRole("menuitem")
    .map((m) => m.textContent);
  expect(names.slice(0, 3)).toEqual(["People", "Duplicates", "Declutter"]);
  await userEvent.click(screen.getByRole("menuitem", { name: "Declutter" }));
  expect(onDeclutter).toHaveBeenCalled();
});

test("what went wrong in the last change shows even when an earlier change can be undone", async () => {
  render(
    <AppMenu
      status={idle}
      owner
      onSettings={() => {}}
      onPhone={() => {}}
      change={{
        summary: "Couldn't delete IMG_2.jpg: permission denied",
        state: "done",
        canUndo: true,
        canRedo: false,
        undo: "Deleted IMG_1.jpg",
        problem: "Couldn't delete IMG_2.jpg: permission denied",
      }}
    />,
  );
  const menu = await open();
  expect(within(menu.parentElement!).getByText("Couldn't delete IMG_2.jpg: permission denied")).toBeTruthy();
  expect(screen.getByRole("menuitem", { name: "Undo" })).toBeTruthy();
});

test("☰ on this computer: Start with this computer (saying On or Off) and Quit HomePix, after a line", async () => {
  const onStart = vi.fn();
  const onQuit = vi.fn();
  render(
    <AppMenu
      status={idle}
      owner
      onSettings={() => {}}
      onPhone={() => {}}
      startWithComputer={false}
      onStartWithComputer={onStart}
      onQuit={onQuit}
    />,
  );
  await open();
  expect(rows()).toEqual(["Settings", "Use on your phone", "Start with this computer", "Quit HomePix"]);
  expect(screen.getByRole("menuitem", { name: "Start with this computer" })).toHaveAccessibleDescription("Off");
  expect(screen.getAllByRole("separator")).toHaveLength(1);
  await userEvent.click(screen.getByRole("menuitem", { name: "Start with this computer" }));
  expect(onStart).toHaveBeenCalled();
  await open();
  await userEvent.click(screen.getByRole("menuitem", { name: "Quit HomePix" }));
  expect(onQuit).toHaveBeenCalled();
});

test("☰ says On once it starts with this computer", async () => {
  render(
    <AppMenu
      status={idle}
      owner
      onSettings={() => {}}
      onPhone={() => {}}
      startWithComputer
      onStartWithComputer={() => {}}
      onQuit={() => {}}
    />,
  );
  await open();
  expect(screen.getByRole("menuitem", { name: "Start with this computer" })).toHaveAccessibleDescription("On");
});

test("☰ on a phone has neither", async () => {
  render(
    <AppMenu
      status={idle}
      owner={false}
      onSettings={() => {}}
      onPhone={() => {}}
      onStartWithComputer={() => {}}
      onQuit={() => {}}
    />,
  );
  await open();
  expect(screen.queryByRole("menuitem", { name: "Quit HomePix" })).toBeNull();
  expect(screen.queryByRole("menuitem", { name: "Start with this computer" })).toBeNull();
});
