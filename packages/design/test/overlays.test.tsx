// SPDX-License-Identifier: Apache-2.0
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { Bar, Button, Dialog, Menu } from "../src/index.ts";

const items = [
  { id: "organize", label: "Organize", description: "Rename into year folders" },
  { id: "declutter", label: "Declutter" },
  { id: "settings", label: "Settings" },
];

test("a bar is a named toolbar and arrow keys move between its buttons", async () => {
  const user = userEvent.setup();
  render(
    <Bar label="homepix">
      <Button>Timeline</Button>
      <Button>Folders</Button>
    </Bar>,
  );
  expect(screen.getByRole("toolbar", { name: "homepix" })).toBeInTheDocument();
  await user.tab();
  expect(screen.getByRole("button", { name: "Timeline" })).toHaveFocus();
  await user.keyboard("{ArrowRight}");
  expect(screen.getByRole("button", { name: "Folders" })).toHaveFocus();
});

test("a menu opens, shows its rows as text, acts and closes", async () => {
  const user = userEvent.setup();
  const onAction = vi.fn();
  render(<Menu label="More" trigger={<Button>Menu</Button>} items={items} onAction={onAction} />);
  await user.click(screen.getByRole("button", { name: "Menu" }));
  expect(screen.getByRole("menu")).toBeInTheDocument();
  expect(screen.getByText("Rename into year folders")).toBeVisible();
  await user.click(screen.getByRole("menuitem", { name: /Organize/ }));
  expect(onAction).toHaveBeenCalledWith("organize");
  await waitFor(() => expect(screen.queryByRole("menu")).not.toBeInTheDocument());
});

test("a menu closes on Escape and gives focus back to its trigger", async () => {
  const user = userEvent.setup();
  render(<Menu label="More" trigger={<Button>Menu</Button>} items={items} onAction={() => {}} />);
  await user.click(screen.getByRole("button", { name: "Menu" }));
  await user.keyboard("{Escape}");
  await waitFor(() => expect(screen.queryByRole("menu")).not.toBeInTheDocument());
  await waitFor(() => expect(screen.getByRole("button", { name: "Menu" })).toHaveFocus());
});

function Organize({ onOpenChange }: { onOpenChange: (open: boolean) => void }) {
  const [open, setOpen] = useState(true);
  return (
    <Dialog
      title="Organize 1,204 photos?"
      isOpen={open}
      onOpenChange={(o) => {
        setOpen(o);
        onOpenChange(o);
      }}
      actions={
        <>
          <Button>Cancel</Button>
          <Button variant="primary">Organize</Button>
        </>
      }
    >
      They're renamed by date and moved into year folders. Undo puts them back.
    </Dialog>
  );
}

test("a dialog is named by its title and closes on Escape", async () => {
  const user = userEvent.setup();
  const onOpenChange = vi.fn();
  render(<Organize onOpenChange={onOpenChange} />);
  expect(screen.getByRole("dialog", { name: "Organize 1,204 photos?" })).toBeInTheDocument();
  await user.keyboard("{Escape}");
  expect(onOpenChange).toHaveBeenCalledWith(false);
});

test("focus stays inside an open dialog", async () => {
  const user = userEvent.setup();
  render(<Organize onOpenChange={() => {}} />);
  const dialog = screen.getByRole("dialog");
  for (let i = 0; i < 4; i++) {
    await user.tab();
    expect(dialog).toContainElement(document.activeElement as HTMLElement);
  }
});

test("a menu's sections are set apart by a line, and its note is plain text, not a row", async () => {
  const user = userEvent.setup();
  render(
    <Menu
      label="More"
      trigger={<Button>Menu</Button>}
      sections={[
        { id: "go", items: [items[0]!, items[2]!] },
        { id: "undo", items: [{ id: "undo", label: "Undo", description: "Deleted IMG_1.jpg" }] },
      ]}
      note={["Up to date"]}
      onAction={() => {}}
    />,
  );
  await user.click(screen.getByRole("button", { name: "Menu" }));
  expect(screen.getAllByRole("menuitem").map((i) => i.textContent)).toEqual([
    "OrganizeRename into year folders",
    "Settings",
    "UndoDeleted IMG_1.jpg",
  ]);
  expect(screen.getAllByRole("separator")).toHaveLength(1);
  expect(screen.getByText("Up to date")).toBeVisible();
  expect(screen.getByText("Up to date").closest("[role=menuitem]")).toBeNull();
});
