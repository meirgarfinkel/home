// SPDX-License-Identifier: Apache-2.0
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { UpdateOffer } from "../src/index.ts";

type Status = {
  version: string | null;
  can_update: boolean;
  offer: string | null;
  restarts: boolean;
  latest?: string | null;
};

function serve(first: Status, after: Partial<Record<string, Status | number>> = {}) {
  const calls: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (path: string, init?: RequestInit) => {
      const key = `${init?.method ?? "GET"} ${path}`;
      calls.push(key);
      const got = after[key] ?? first;
      if (typeof got === "number") return new Response(JSON.stringify({ detail: "No network." }), { status: got });
      return new Response(JSON.stringify(got));
    }),
  );
  return calls;
}

afterEach(() => vi.unstubAllGlobals());

const current = { version: "1.1.0", can_update: true, offer: null, restarts: true };

test("a copy run from source says so, and Check now tells the newest release", async () => {
  const user = userEvent.setup();
  const source = { version: null, can_update: false, offer: null, restarts: false };
  serve(source, { "POST /api/update/check": { ...source, latest: "0.2.0" } as Status });
  render(<UpdateOffer app="HomePix" />);
  expect(
    await screen.findByText("HomePix runs from its source code here, so it updates with the code."),
  ).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Check now" }));
  expect(await screen.findByText("The newest release is HomePix 0.2.0.")).toBeInTheDocument();
});

test("check now says when this is the newest version", async () => {
  const user = userEvent.setup();
  serve(current);
  render(<UpdateOffer app="HomePix" />);
  expect(await screen.findByText("HomePix 1.1.0")).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Check now" }));
  expect(await screen.findByText("This is the newest version.")).toBeInTheDocument();
});

test("check now says why it couldn't check", async () => {
  const user = userEvent.setup();
  serve(current, { "POST /api/update/check": 502 });
  render(<UpdateOffer app="HomePix" />);
  await user.click(await screen.findByRole("button", { name: "Check now" }));
  expect(await screen.findByText("No network.")).toBeInTheDocument();
});

test("a ready update is offered, and updating says the app will open again", async () => {
  const user = userEvent.setup();
  const calls = serve({ ...current, offer: "1.2.0" });
  render(<UpdateOffer app="HomePix" />);
  expect(await screen.findByText("HomePix 1.2.0 is ready.")).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Update and restart" }));
  expect(calls).toContain("POST /api/update");
  expect(await screen.findByText("HomePix is updating and will open again in a moment.")).toBeInTheDocument();
});

test("a package update opens the computer's installer instead", async () => {
  const user = userEvent.setup();
  serve({ ...current, offer: "1.2.0", restarts: false });
  render(<UpdateOffer app="HomeDocs" />);
  await user.click(await screen.findByRole("button", { name: "Open the installer" }));
  expect(
    await screen.findByText("Your computer's installer opened. Restart HomeDocs once it's done."),
  ).toBeInTheDocument();
});

test("a .deb on a computer with no screen shows the command to update it, with no installer button", async () => {
  serve({
    ...current,
    offer: "1.2.0",
    restarts: false,
    by_hand: "sudo apt install /home/ann/.local/share/homepix/updates/homepix_1.2.0_arm64.deb",
  } as Status);
  render(<UpdateOffer app="HomePix" />);
  expect(
    await screen.findByText("HomePix 1.2.0 is ready. To update, type this on the computer HomePix runs on:"),
  ).toBeInTheDocument();
  expect(
    screen.getByText("sudo apt install /home/ann/.local/share/homepix/updates/homepix_1.2.0_arm64.deb"),
  ).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Open the installer" })).not.toBeInTheDocument();
});
