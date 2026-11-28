// SPDX-License-Identifier: AGPL-3.0-or-later
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { AddFolder } from "../src/timeline/AddFolder.tsx";
import { SizeButtons } from "../src/timeline/SizeButtons.tsx";
import { StatusMenu } from "../src/timeline/StatusMenu.tsx";
import { TimelineView } from "../src/timeline/Timeline.tsx";
import { useCols } from "../src/timeline/useCols.ts";
import { useTimeline } from "../src/timeline/useTimeline.ts";
import { mockApi } from "./fetch.ts";

const thumbs = { format: "webp", sizes: [256, 640] };
const idle = { state: "idle", done: 0, total: 0, scanning: null, offline: [], unreadable: 0, message: null };
const fp = (i: number) => i.toString(16).padStart(40, "0");

function month(n: number, video = false) {
  return {
    ids: Array.from({ length: n }, (_, i) => i + 1),
    kinds: video ? `v${"p".repeat(n - 1)}` : "p".repeat(n),
    durations: video ? { "1": 75 } : {},
    fingerprints: Array.from({ length: n }, (_, i) => fp(i + 1)),
  };
}

function View(props: { me: Parameters<typeof TimelineView>[0]["me"]; cols: number }) {
  const timeline = useTimeline();
  return <TimelineView {...props} timeline={timeline} />;
}

function Status() {
  const timeline = useTimeline();
  return timeline.data ? <StatusMenu status={timeline.data.status} /> : null;
}

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

test("months show as headings with their counts, and tiles as plain images", async () => {
  mockApi({
    "/api/timeline": {
      months: [
        { month: "2026-03", count: 23 },
        { month: "2026-01", count: 1 },
      ],
      status: idle,
      thumbs,
    },
    "/api/timeline/2026-03": month(23, true),
    "/api/timeline/2026-01": month(1),
  });
  const { container } = render(<View me={{ kind: "owner" }} cols={5} />);
  expect(await screen.findByRole("heading", { name: "March 2026" })).toBeInTheDocument();
  expect(screen.getByText("23 photos")).toBeInTheDocument();
  expect(await screen.findByText("1 photo")).toBeInTheDocument();
  const img = await screen.findAllByRole("img");
  expect(img[0]).toHaveAttribute("src", expect.stringMatching(/^\/thumbs\/[0-9a-f]{40}-(256|640)\.webp$/));
  expect(screen.getByText("1:15")).toBeInTheDocument(); // the video's length
  expect(container.querySelector("[title]")).toBeNull();
});

test("an empty timeline points the owner to Add folder", async () => {
  mockApi({ "/api/timeline": { months: [], status: idle, thumbs } });
  render(<View me={{ kind: "owner" }} cols={5} />);
  expect(await screen.findByText(/with Add folder above/)).toBeInTheDocument();
});

test("on the phone an empty timeline says where to add folders", async () => {
  mockApi({ "/api/timeline": { months: [], status: idle, thumbs } });
  render(<View me={{ kind: "tailnet", login: "z", name: "Zoë", device: "pixel" }} cols={3} />);
  expect(await screen.findByText("Add folders on the computer HomePix runs on.")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Add folder" })).toBeNull();
});

test("the status is in the menu, in words, not above the library", async () => {
  mockApi({
    "/api/timeline": {
      months: [{ month: "2026-03", count: 2 }],
      status: {
        state: "indexing",
        done: 312,
        total: 1204,
        scanning: null,
        offline: [{ label: "Photos backup", count: 1204 }],
        unreadable: 12,
        message: null,
      },
      thumbs,
    },
    "/api/timeline/2026-03": month(2),
  });
  render(<View me={{ kind: "owner" }} cols={5} />);
  await screen.findByRole("heading", { name: "March 2026" });
  expect(screen.queryByText("Indexing 312 of 1,204")).toBeNull();
  render(<Status />);
  await userEvent.click(await screen.findByRole("button", { name: "Menu" }));
  expect(await screen.findByText("Indexing 312 of 1,204")).toBeInTheDocument();
  expect(screen.getByText("Photos backup is unplugged: 1,204 photos offline")).toBeInTheDocument();
  expect(screen.getByText("12 files couldn't be read")).toBeInTheDocument();
});

test("the menu says when everything is up to date", async () => {
  mockApi({ "/api/timeline": { months: [], status: idle, thumbs } });
  render(<Status />);
  await userEvent.click(await screen.findByRole("button", { name: "Menu" }));
  expect(await screen.findByText("Up to date")).toBeInTheDocument();
});

function Sizes() {
  const [cols, setCols] = useCols(1280);
  return (
    <>
      <SizeButtons cols={cols} onChange={setCols} />
      <output>{cols}</output>
    </>
  );
}

test("− and + step through the sizes, stop at the ends, and are remembered", async () => {
  render(<Sizes />);
  const out = screen.getByRole("status");
  expect(out).toHaveTextContent("5");
  const bigger = screen.getByRole("button", { name: "Bigger tiles" });
  const smaller = screen.getByRole("button", { name: "Smaller tiles" });
  await userEvent.click(bigger);
  expect(out).toHaveTextContent("4");
  for (let i = 0; i < 4; i++) await userEvent.click(bigger);
  expect(out).toHaveTextContent("2");
  expect(bigger).toBeDisabled();
  for (let i = 0; i < 6; i++) await userEvent.click(smaller);
  expect(out).toHaveTextContent("9");
  expect(smaller).toBeDisabled();
  expect(localStorage.getItem("homepix.cols")).toBe("9");
  expect(bigger).not.toHaveAttribute("title");
});

test("Ctrl + scroll wheel changes the size", async () => {
  render(<Sizes />);
  const out = screen.getByRole("status");
  await act(async () => {
    window.dispatchEvent(new WheelEvent("wheel", { deltaY: -100, ctrlKey: true, cancelable: true }));
  });
  expect(out).toHaveTextContent("4");
  await act(async () => {
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "-", ctrlKey: true, cancelable: true }));
  });
  expect(out).toHaveTextContent("5");
});

test("Add folder reports what happened", async () => {
  const fetchMock = mockApi({});
  fetchMock.mockImplementationOnce(async () => Response.json({ result: "overlaps", label: "Pictures" }));
  const added = vi.fn();
  render(<AddFolder onAdded={added} />);
  await userEvent.click(screen.getByRole("button", { name: "Add folder" }));
  expect(await screen.findByText("That folder overlaps Pictures, which is already in HomePix.")).toBeInTheDocument();
  expect(added).not.toHaveBeenCalled();
});

test("while a folder is looked through, and when indexing stops, the menu says so", async () => {
  mockApi({
    "/api/timeline": { months: [], status: { ...idle, state: "indexing", scanning: "Pictures" }, thumbs },
  });
  const { unmount } = render(<Status />);
  await userEvent.click(await screen.findByRole("button", { name: "Menu" }));
  expect(await screen.findByText("Looking through Pictures…")).toBeInTheDocument();
  unmount();
  mockApi({
    "/api/timeline": {
      months: [],
      status: { ...idle, state: "error", message: "Indexing stopped: disk full. Trying again shortly." },
      thumbs,
    },
  });
  render(<Status />);
  await userEvent.click(await screen.findByRole("button", { name: "Menu" }));
  expect(await screen.findByText("Indexing stopped: disk full. Trying again shortly.")).toBeInTheDocument();
});

test("Add folder explains a hidden folder", async () => {
  const fetchMock = mockApi({});
  fetchMock.mockImplementationOnce(async () => Response.json({ result: "hidden", label: ".p" }));
  render(<AddFolder onAdded={() => {}} />);
  await userEvent.click(screen.getByRole("button", { name: "Add folder" }));
  expect(
    await screen.findByText("HomePix doesn't add hidden folders (names starting with a dot)."),
  ).toBeInTheDocument();
});
