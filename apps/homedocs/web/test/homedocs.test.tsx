// SPDX-License-Identifier: AGPL-3.0-or-later
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Ask } from "../src/Ask.tsx";
import * as api from "../src/api.ts";
import { FirstRun } from "../src/FirstRun.tsx";

afterEach(() => vi.restoreAllMocks());

test("a question that's answered shows the answer with its source", async () => {
  vi.spyOn(api, "ask").mockResolvedValue({
    status: "answered",
    pieces: [
      { file: "Lease.txt", where: "p. 2", phrase: "", sentence: "Rent is due on the 1st.", context: "", sure: true },
    ],
    closest: [],
  });
  render(<Ask />);
  await userEvent.type(screen.getByRole("textbox"), "When is rent due?");
  await userEvent.click(screen.getByRole("button", { name: "Ask" }));
  expect(await screen.findByText("The answer")).toBeInTheDocument();
  expect(screen.getByText("Rent is due on the 1st.")).toBeInTheDocument();
  expect(screen.getByText("Lease.txt, p. 2")).toBeInTheDocument();
});

test("when the documents don't say, the closest passages are shown", async () => {
  vi.spyOn(api, "ask").mockResolvedValue({
    status: "not_found",
    pieces: [],
    closest: [{ file: "Policy.pdf", where: "", passage: "Deductible is $500." }],
  });
  render(<Ask />);
  await userEvent.type(screen.getByRole("textbox"), "Pet policy?");
  await userEvent.click(screen.getByRole("button", { name: "Ask" }));
  expect(await screen.findByText("Your documents don't say.")).toBeInTheDocument();
  expect(screen.getByText("Deductible is $500.")).toBeInTheDocument();
});

test("the first run: a folder is added, then reading starts", async () => {
  const add = vi.spyOn(api, "addFolder").mockResolvedValue({} as api.Settings);
  const done = vi.spyOn(api, "firstRunDone").mockResolvedValue({} as api.Settings);
  vi.spyOn(api, "startModels").mockResolvedValue({ state: "downloading", done: 0, total: 10, file: null, error: null });
  vi.spyOn(api, "getModels").mockResolvedValue({ state: "done", done: 10, total: 10, file: null, error: null });
  const onDone = vi.fn();
  render(<FirstRun onDone={onDone} />);
  await userEvent.type(screen.getByRole("textbox"), "/home/ann/Documents");
  await userEvent.click(screen.getByRole("button", { name: "Continue" }));
  await waitFor(() => expect(screen.getByText("Reading your documents")).toBeInTheDocument(), { timeout: 3000 });
  expect(add).toHaveBeenCalledWith("/home/ann/Documents");
  expect(done).toHaveBeenCalled();
});
