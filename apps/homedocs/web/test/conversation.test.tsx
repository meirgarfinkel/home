// SPDX-License-Identifier: AGPL-3.0-or-later
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Ask } from "../src/Ask.tsx";
import * as api from "../src/api.ts";

afterEach(() => vi.restoreAllMocks());

const place = { file_id: 1, page: null, offline: false, where: "" };

function piece(file: string, sentence: string, passage_id: number): api.Piece {
  return { ...place, file, passage_id, phrase: sentence, sentence, context: sentence, sure: true };
}

const RENT = piece("Lease.txt", "Rent is $1,850.", 11);
const ROUTER = piece("Wifi.txt", "The password is on the router.", 12);

function answered(...pieces: api.Piece[]): api.Answer {
  return { status: "answered", pieces, closest: [], about: null, passage_ids: pieces.map((p) => p.passage_id) };
}

function streams(...events: api.MoreEvent[]) {
  return vi.spyOn(api, "more").mockImplementation(async (_body, onEvent) => {
    for (const e of events) onEvent(e);
  });
}

async function askIt(question: string) {
  await userEvent.type(screen.getByRole("searchbox"), question);
  await userEvent.click(screen.getByRole("button", { name: "Ask" }));
}

test("shows the quotes, then the parts, then the written answer", async () => {
  vi.spyOn(api, "ask").mockResolvedValue(answered(RENT));
  const more = streams(
    { type: "part", part: "Where is the router password?", pieces: [ROUTER] },
    { type: "text", text: "Rent is" },
    {
      type: "done",
      text: "Rent is $1,850. The password is on the router.",
      sentences: [
        { start: 0, end: 15, checked: true, backed: true, passage_id: 11 },
        { start: 16, end: 46, checked: true, backed: true, passage_id: 12 },
      ],
      seconds: 3,
      first_word: 1,
    },
  );
  render(<Ask onAdd={() => {}} />);
  await askIt("Rent, and the router password?");
  expect(await screen.findByText("Rent is $1,850.")).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Where is the router password?" })).toBeInTheDocument();
  expect(screen.getByText("The password is on the router.")).toBeInTheDocument();
  expect(screen.getByText("In short")).toBeInTheDocument();
  expect(screen.getByRole("searchbox")).toHaveAttribute("placeholder", "Ask a follow-up");
  expect(screen.getByText("Rent is $1,850. The password is on the router.")).toBeInTheDocument();
  expect(more).toHaveBeenCalledWith(
    { question: "Rent, and the router password?", history: [], quoted: [11] },
    expect.any(Function),
    expect.any(AbortSignal),
  );
});

test("shows Writing… while the answer comes", async () => {
  vi.spyOn(api, "ask").mockResolvedValue(answered(RENT));
  vi.spyOn(api, "more").mockImplementation(async (_b, onEvent) => {
    onEvent({ type: "text", text: "Rent" });
    await new Promise(() => {}); // (never ends)
  });
  render(<Ask onAdd={() => {}} />);
  await askIt("Rent?");
  expect(await screen.findByText("Writing…")).toBeInTheDocument();
});

test("a summary sits above the list", async () => {
  vi.spyOn(api, "ask").mockResolvedValue({
    status: "about",
    pieces: [],
    closest: [],
    passage_ids: [21, 22],
    about: {
      subject: "the Lee family",
      files: [
        { ...place, file: "Card.txt", lines: [piece("Card.txt", "Ann Lee was born in 1983.", 21)] },
        { ...place, file_id: 2, file: "School.txt", lines: [piece("School.txt", "Student: Jo Lee.", 22)] },
      ],
    },
  });
  streams({
    type: "done",
    text: "The Lees are Ann and Jo.",
    sentences: [{ start: 0, end: 24, checked: true, backed: true, passage_id: 21 }],
    seconds: 9,
    first_word: 5,
  });
  render(<Ask onAdd={() => {}} />);
  await askIt("Tell me about the Lee family");
  const summary = await screen.findByText("The Lees are Ann and Jo.");
  const card = screen.getByRole("link", { name: "Card.txt" });
  expect(screen.getByText("In short")).toBeInTheDocument();
  expect(summary.compareDocumentPosition(card) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  expect(screen.getByText("Ann Lee was born in 1983.")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "School.txt" })).toBeInTheDocument();
});

test("a list the model found replaces your documents don't say", async () => {
  vi.spyOn(api, "ask").mockResolvedValue({
    status: "not_found",
    pieces: [],
    closest: [],
    about: null,
    passage_ids: [],
  });
  streams({
    type: "about",
    list: { subject: "the Lees", files: [{ ...place, file: "Card.txt", lines: [piece("Card.txt", "Ann Lee.", 21)] }] },
  });
  render(<Ask onAdd={() => {}} />);
  await askIt("Anything on the Lees?");
  expect(await screen.findByText("Ann Lee.")).toBeInTheDocument();
  expect(screen.queryByText("Your documents don't say.")).not.toBeInTheDocument();
});

test("nothing about a subject says so", async () => {
  vi.spyOn(api, "ask").mockResolvedValue({
    status: "not_found",
    pieces: [],
    closest: [],
    about: null,
    passage_ids: [],
  });
  streams({ type: "nothing", subject: "the Marsh boat" });
  render(<Ask onAdd={() => {}} />);
  await askIt("Anything on the Marsh boat?");
  expect(await screen.findByText("Your documents don't say anything about the Marsh boat.")).toBeInTheDocument();
});

test("marks a sentence with nothing behind it", async () => {
  vi.spyOn(api, "ask").mockResolvedValue(answered(RENT));
  streams({
    type: "done",
    text: "Rent is $1,850. Pets are free.",
    sentences: [
      { start: 0, end: 15, checked: true, backed: true, passage_id: 11 },
      { start: 16, end: 30, checked: true, backed: false, passage_id: null },
    ],
    seconds: 2,
    first_word: 1,
  });
  render(<Ask onAdd={() => {}} />);
  await askIt("Rent?");
  expect(await screen.findByText("(not found in your documents)")).toBeInTheDocument();
  expect(screen.getByText(/Pets are free\./)).toHaveClass("hd-unbacked");
});

test("shows the reason when the written answer is off", async () => {
  vi.spyOn(api, "ask").mockResolvedValue(answered(RENT));
  streams({ type: "off", why: "The written answer isn't set up yet." });
  render(<Ask onAdd={() => {}} />);
  await askIt("Rent?");
  expect(await screen.findByText("The written answer isn't set up yet.")).toBeInTheDocument();
  expect(screen.queryByText("Writing…")).not.toBeInTheDocument();
});

test("a new question drops the old stream", async () => {
  vi.spyOn(api, "ask").mockResolvedValueOnce(answered(RENT)).mockResolvedValueOnce(answered(ROUTER));
  const late: ((e: api.MoreEvent) => void)[] = [];
  const signals: AbortSignal[] = [];
  vi.spyOn(api, "more").mockImplementation(async (_b, onEvent, signal) => {
    signals.push(signal);
    if (late.length === 0) {
      late.push(onEvent);
      await new Promise(() => {});
    }
  });
  render(<Ask onAdd={() => {}} />);
  await askIt("Rent?");
  await waitFor(() => expect(late).toHaveLength(1));
  await askIt("Router?");
  await screen.findByText("The password is on the router.");
  expect(signals[0]?.aborted).toBe(true);
  late[0]?.({ type: "text", text: "Too late." });
  expect(screen.queryByText("Too late.")).not.toBeInTheDocument();
});

test("follow-up sends the earlier turns", async () => {
  const ask = vi.spyOn(api, "ask").mockResolvedValueOnce(answered(RENT)).mockResolvedValueOnce(answered(ROUTER));
  streams();
  render(<Ask onAdd={() => {}} />);
  await askIt("Rent?");
  await screen.findByText("Rent is $1,850.");
  await askIt("And the router?");
  await screen.findByText("The password is on the router.");
  expect(ask).toHaveBeenLastCalledWith("And the router?", [{ question: "Rent?", passage_ids: [11] }]);
  const [first, second] = screen.getAllByRole("article");
  expect(within(first as HTMLElement).getByRole("heading", { level: 2 })).toHaveTextContent("Rent?");
  expect(within(second as HTMLElement).getByRole("heading", { level: 2 })).toHaveTextContent("And the router?");
});

test("new conversation empties the page", async () => {
  const ask = vi.spyOn(api, "ask").mockResolvedValue(answered(RENT));
  streams();
  render(<Ask onAdd={() => {}} />);
  expect(screen.queryByRole("button", { name: "New conversation" })).not.toBeInTheDocument();
  await askIt("Rent?");
  await screen.findByText("Rent is $1,850.");
  await userEvent.click(screen.getByRole("button", { name: "New conversation" }));
  expect(screen.queryByText("Rent is $1,850.")).not.toBeInTheDocument();
  await askIt("Rent again?");
  expect(ask).toHaveBeenLastCalledWith("Rent again?", []);
});
