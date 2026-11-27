// SPDX-License-Identifier: Apache-2.0
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ArrowLeft } from "lucide-react";
import { Button, Pebble } from "../src/index.ts";

test("a primary button has its variant class", () => {
  render(<Button variant="primary">Organize</Button>);
  expect(screen.getByRole("button", { name: "Organize" })).toHaveClass("ds-button", "ds-button--primary");
});

test("a button is plain by default", () => {
  render(<Button>Cancel</Button>);
  expect(screen.getByRole("button", { name: "Cancel" })).toHaveClass("ds-button--plain");
});

test("forceState adds its class", () => {
  render(<Button forceState="pressed">Cancel</Button>);
  expect(screen.getByRole("button", { name: "Cancel" })).toHaveClass("is-pressed");
});

test("a pebble is named by its label", () => {
  render(<Pebble label="Back" icon={<ArrowLeft />} />);
  expect(screen.getByRole("button", { name: "Back" })).toHaveClass("ds-pebble");
});

test("a pebble without a label is a type error", () => {
  // @ts-expect-error label is required
  const element = <Pebble icon={<ArrowLeft />} />;
  expect(element).toBeTruthy();
});

test("a mouse click does not show focus; Tab does", async () => {
  const user = userEvent.setup();
  render(<Button>Cancel</Button>);
  const button = screen.getByRole("button", { name: "Cancel" });
  await user.click(button);
  expect(button).not.toHaveAttribute("data-focus-visible");
  await user.tab();
  await user.tab({ shift: true });
  expect(button).toHaveAttribute("data-focus-visible");
});

test("a disabled button does not press", async () => {
  const user = userEvent.setup();
  const onPress = vi.fn();
  render(
    <Button isDisabled onPress={onPress}>
      Organize
    </Button>,
  );
  const button = screen.getByRole("button", { name: "Organize" });
  await user.click(button);
  expect(button).toHaveAttribute("data-disabled");
  expect(onPress).not.toHaveBeenCalled();
});
