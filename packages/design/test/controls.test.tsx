// SPDX-License-Identifier: Apache-2.0
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { Checkbox, SegmentedControl, Slider, Switch } from "../src/index.ts";

type View = "timeline" | "folders" | "people";
const options: { id: View; label: string }[] = [
  { id: "timeline", label: "Timeline" },
  { id: "folders", label: "Folders" },
  { id: "people", label: "People" },
];

function Views({ onChange }: { onChange: (id: View) => void }) {
  const [selected, setSelected] = useState<View>("timeline");
  return (
    <SegmentedControl
      label="View"
      options={options}
      selected={selected}
      onChange={(id) => {
        setSelected(id);
        onChange(id);
      }}
    />
  );
}

test("choosing a segment selects it", async () => {
  const user = userEvent.setup();
  const onChange = vi.fn();
  render(<Views onChange={onChange} />);
  await user.click(screen.getByRole("radio", { name: "Folders" }));
  expect(onChange).toHaveBeenCalledWith("folders");
  expect(screen.getByRole("radio", { name: "Folders" })).toBeChecked();
  expect(screen.getByRole("radio", { name: "Timeline" })).not.toBeChecked();
});

test("choosing the selected segment again keeps it selected", async () => {
  const user = userEvent.setup();
  render(<Views onChange={() => {}} />);
  await user.click(screen.getByRole("radio", { name: "Timeline" }));
  expect(screen.getByRole("radio", { name: "Timeline" })).toBeChecked();
});

test("a switch toggles on click and on Space", async () => {
  const user = userEvent.setup();
  render(<Switch>Ask me before importing</Switch>);
  const sw = screen.getByRole("switch", { name: "Ask me before importing" });
  await user.click(sw);
  expect(sw).toBeChecked();
  await user.keyboard(" ");
  expect(sw).not.toBeChecked();
});

test("a checkbox toggles on click", async () => {
  const user = userEvent.setup();
  render(<Checkbox>Include videos</Checkbox>);
  const box = screen.getByRole("checkbox", { name: "Include videos" });
  await user.click(box);
  expect(box).toBeChecked();
});

test("a slider moves by its step with the arrow keys", async () => {
  const user = userEvent.setup();
  render(<Slider label="Size" defaultValue={50} step={10} />);
  const slider = screen.getByRole("slider", { name: "Size" });
  await user.click(slider);
  await user.keyboard("{ArrowRight}");
  expect(slider).toHaveValue("60");
});
