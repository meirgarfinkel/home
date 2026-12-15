// SPDX-License-Identifier: Apache-2.0
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AppUpdateOffer } from "../src/index.ts";

type Answer = { offer: string | null; said: string | null };

/** A phone app's window.HomeAppUpdates: each call is noted, and answered with the next of [answers]. */
function app(...answers: Answer[]) {
  const calls: string[] = [];
  const answer = (what: string) => {
    calls.push(what);
    const detail = answers.shift();
    if (detail) setTimeout(() => window.dispatchEvent(new CustomEvent("home-app-update", { detail })), 0);
  };
  Object.assign(window, {
    HomeAppUpdates: { version: () => "0.5", check: () => answer("check"), update: () => answer("update") },
  });
  return calls;
}

afterEach(() => {
  delete (window as { HomeAppUpdates?: unknown }).HomeAppUpdates;
});

test("outside the phone app it shows nothing", () => {
  const { container } = render(<AppUpdateOffer app="HomePix" />);
  expect(container).toBeEmptyDOMElement();
});

test("it checks quietly, then Check now says this is the newest", async () => {
  const user = userEvent.setup();
  const calls = app(
    { offer: null, said: "This is the newest version." },
    { offer: null, said: "This is the newest version." },
  );
  render(<AppUpdateOffer app="HomeView" />);
  expect(screen.getByText("HomeView app 0.5")).toBeInTheDocument();
  await act(() => new Promise((r) => setTimeout(r, 10)));
  expect(screen.queryByText("This is the newest version.")).not.toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Check now" }));
  expect(await screen.findByText("This is the newest version.")).toBeInTheDocument();
  expect(calls).toEqual(["check", "check"]);
});

test("a newer version is offered, and Update hands it to the phone", async () => {
  const user = userEvent.setup();
  const calls = app({ offer: "0.6", said: null }, { offer: "0.6", said: "Android asks you to confirm the update." });
  render(<AppUpdateOffer app="HomeDocs" />);
  expect(await screen.findByText("HomeDocs app 0.6 is ready.")).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Update" }));
  expect(await screen.findByText("Android asks you to confirm the update.")).toBeInTheDocument();
  expect(calls).toEqual(["check", "update"]);
});
