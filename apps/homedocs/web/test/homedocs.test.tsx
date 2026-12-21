// SPDX-License-Identifier: AGPL-3.0-or-later
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { App } from "../src/App.tsx";
import { Ask } from "../src/Ask.tsx";
import * as api from "../src/api.ts";
import { FirstRun } from "../src/FirstRun.tsx";

afterEach(() => vi.restoreAllMocks());

test("a question that's answered shows the answer with its source", async () => {
  vi.spyOn(api, "ask").mockResolvedValue({
    status: "answered",
    pieces: [
      {
        file: "Lease.txt",
        file_id: 1,
        page: 2,
        offline: false,
        where: "p. 2",
        phrase: "",
        sentence: "Rent is due on the 1st.",
        context: "",
        sure: true,
        passage_id: 1,
      },
    ],
    closest: [],
    about: null,
    passage_ids: [1],
  });
  render(<Ask onAdd={() => {}} />);
  await userEvent.type(screen.getByRole("searchbox"), "When is rent due?");
  await userEvent.click(screen.getByRole("button", { name: "Ask" }));
  expect(await screen.findByRole("heading", { name: "When is rent due?" })).toBeInTheDocument(); // (the question, above)
  expect(screen.getByRole("heading", { name: "Answer" })).toBeInTheDocument();
  expect(screen.getByRole("searchbox")).toHaveValue(""); // (cleared for the next question)
  expect(screen.getByText("Rent is due on the 1st.")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "Lease.txt" })).toBeInTheDocument();
  expect(screen.getByText(", p. 2")).toBeInTheDocument();
});

test("when the documents don't say, the closest passages are shown", async () => {
  vi.spyOn(api, "ask").mockResolvedValue({
    status: "not_found",
    pieces: [],
    closest: [
      { file: "Policy.pdf", file_id: 2, page: null, offline: false, where: "", passage: "Deductible is $500." },
    ],
    about: null,
    passage_ids: [],
  });
  render(<Ask onAdd={() => {}} />);
  await userEvent.type(screen.getByRole("searchbox"), "Pet policy?");
  await userEvent.click(screen.getByRole("button", { name: "Ask" }));
  expect(await screen.findByText("Your documents don't say.")).toBeInTheDocument();
  expect(screen.getByText("Deductible is $500.")).toBeInTheDocument();
});

test("the ✕ clears the question", async () => {
  render(<Ask onAdd={() => {}} />);
  await userEvent.type(screen.getByRole("searchbox"), "Pet policy?");
  await userEvent.click(screen.getByRole("button", { name: "Clear search" }));
  expect(screen.getByRole("searchbox")).toHaveValue("");
});

test("the first run: a folder is chosen in the computer's window, the models come, then reading starts", async () => {
  const chosen = {
    folders: ["/home/ann/Documents"],
    left_out: [],
    start_with_computer: false,
    first_run_done: false,
    added_folder: "",
  };
  const pick = vi.spyOn(api, "pickFolder").mockResolvedValue({ ...chosen, result: "added" });
  const done = vi.spyOn(api, "firstRunDone").mockResolvedValue({} as api.Settings);
  vi.spyOn(api, "startModels").mockResolvedValue({ state: "downloading", done: 0, total: 10, file: null, error: null });
  vi.spyOn(api, "getModels").mockResolvedValue({ state: "done", done: 10, total: 10, file: null, error: null });
  render(<FirstRun onDone={vi.fn()} />);
  await userEvent.click(screen.getByRole("button", { name: "Choose a folder" }));
  expect(await screen.findByText("/home/ann/Documents")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Continue" }));
  await waitFor(() => expect(screen.getByText("Reading your documents")).toBeInTheDocument(), { timeout: 3000 });
  expect(pick).toHaveBeenCalled();
  expect(done).toHaveBeenCalled();
});

test("a fresh install opens into the setup on the computer, and a phone never sees it", async () => {
  vi.spyOn(api, "getStatus").mockResolvedValue({ first_run_done: false, tailnet_url: null });
  const me = vi.spyOn(api, "getMe").mockResolvedValue({ kind: "owner" });
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ finished: false }))));
  const { unmount } = render(<App />);
  expect(await screen.findByText("Step 1 of 3")).toBeVisible();
  unmount();
  me.mockResolvedValue({ kind: "tailnet", login: null, name: null, device: null });
  render(<App />);
  expect(await screen.findByRole("toolbar", { name: "HomeDocs" })).toBeInTheDocument();
  expect(screen.queryByText("Step 1 of 3")).toBeNull();
  vi.unstubAllGlobals();
});
