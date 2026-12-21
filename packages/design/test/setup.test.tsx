// SPDX-License-Identifier: Apache-2.0
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { type PhoneState, Setup, TailscaleSignIn } from "../src/index.ts";

const phoneIn = (state: string, extra: Partial<PhoneState> = {}): PhoneState => ({
  state,
  signInUrl: null,
  address: null,
  message: null,
  ...extra,
});

function renderSetup(phone: PhoneState, setAutoStart = vi.fn().mockResolvedValue(undefined)) {
  const onFinished = vi.fn();
  render(
    <Setup
      app="HomePix"
      icon="/icon.svg"
      setAutoStart={setAutoStart}
      getPhone={() => Promise.resolve(phone)}
      lastTitle="Your photos"
      onFinished={onFinished}
    >
      {(finish) => (
        <button type="button" onClick={() => void finish()}>
          Done here
        </button>
      )}
    </Setup>,
  );
  return { setAutoStart, onFinished };
}

const next = () => userEvent.click(screen.getByRole("button", { name: "Continue" }));

beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ finished: true }))));
});
afterEach(() => vi.unstubAllGlobals());

test("step 1 is Auto start, with the switch already on", async () => {
  const { setAutoStart } = renderSetup(phoneIn("starting"));
  expect(screen.getByText("Step 1 of 3")).toBeVisible();
  expect(screen.getByRole("heading", { name: "Auto start" })).toBeVisible();
  expect(screen.getByRole("switch", { name: "Start HomePix when you log in to this computer" })).toBeChecked();
  expect(screen.queryByRole("button", { name: "Back" })).toBeNull();
  await next();
  expect(setAutoStart).toHaveBeenCalledWith(true);
  expect(await screen.findByText("Step 2 of 3")).toBeVisible();
});

test("Continue saves the switch as it stands", async () => {
  const { setAutoStart } = renderSetup(phoneIn("starting"));
  await userEvent.click(screen.getByRole("switch"));
  await next();
  expect(setAutoStart).toHaveBeenCalledWith(false);
});

test("a failed save says so and lets them go on", async () => {
  const setAutoStart = vi.fn().mockRejectedValue(new Error("No systemd here."));
  renderSetup(phoneIn("starting"), setAutoStart);
  await next();
  expect(await screen.findByRole("alert")).toHaveTextContent("No systemd here.");
  await userEvent.click(screen.getByRole("button", { name: "Continue anyway" }));
  expect(await screen.findByText("Step 2 of 3")).toBeVisible();
});

test("signing in: the sign-in button, and Later", async () => {
  renderSetup(phoneIn("needs-login", { signInUrl: "https://login.example/a" }));
  await next();
  expect(await screen.findByRole("button", { name: "Sign in with Tailscale" })).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Later" }));
  expect(await screen.findByText("Step 3 of 3")).toBeVisible();
  expect(screen.getByRole("heading", { name: "Your photos" })).toBeVisible();
});

test("Later skips while connecting", async () => {
  renderSetup(phoneIn("starting"));
  await next();
  expect(await screen.findByText("Connecting to Tailscale…")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button", { name: "Later" }));
  expect(await screen.findByText("Step 3 of 3")).toBeVisible();
});

test("once connected it shows the address, and Continue", async () => {
  renderSetup(phoneIn("ready", { address: "https://homepix.example.ts.net" }));
  await next();
  expect(await screen.findByText("https://homepix.example.ts.net")).toBeVisible();
  expect(screen.queryByRole("button", { name: "Later" })).toBeNull();
  await next();
  expect(await screen.findByText("Step 3 of 3")).toBeVisible();
});

test("an error shows its message, and Continue", async () => {
  renderSetup(phoneIn("error", { message: "Tailscale isn't part of this copy." }));
  await next();
  expect(await screen.findByText("Tailscale isn't part of this copy.")).toBeVisible();
  await next();
  expect(await screen.findByText("Step 3 of 3")).toBeVisible();
});

test("Back goes a step back", async () => {
  renderSetup(phoneIn("error", { message: "No Tailscale." }));
  await next();
  await next();
  await screen.findByText("Step 3 of 3");
  await userEvent.click(screen.getByRole("button", { name: "Back" }));
  expect(await screen.findByText("Step 2 of 3")).toBeVisible();
  await userEvent.click(screen.getByRole("button", { name: "Back" }));
  expect(await screen.findByText("Step 1 of 3")).toBeVisible();
});

test("the last step's finish marks the setup finished, then opens the app", async () => {
  const { onFinished } = renderSetup(phoneIn("error", { message: "No Tailscale." }));
  await next();
  await next();
  await userEvent.click(await screen.findByRole("button", { name: "Done here" }));
  await act(() => Promise.resolve());
  expect(fetch).toHaveBeenCalledWith("/api/setup/finish", expect.objectContaining({ method: "POST" }));
  expect(onFinished).toHaveBeenCalled();
});

test.each([
  ["needs-login", "Sign in with Tailscale"],
  ["error", "HomeDocs still works on this computer."],
  ["starting", "Connecting to Tailscale…"],
])("the sign-in, %s", (state, text) => {
  render(
    <TailscaleSignIn app="HomeDocs" phone={phoneIn(state)}>
      <p>Ready</p>
    </TailscaleSignIn>,
  );
  expect(screen.getAllByText(text).length).toBeGreaterThan(0);
  expect(screen.queryByText("Ready")).toBeNull();
});

test("the sign-in, ready, shows what the page puts there", () => {
  render(
    <TailscaleSignIn app="HomeDocs" phone={phoneIn("ready")}>
      <p>Ready</p>
    </TailscaleSignIn>,
  );
  expect(screen.getByText("Ready")).toBeVisible();
});
