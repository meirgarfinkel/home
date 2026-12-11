// SPDX-License-Identifier: AGPL-3.0-or-later
// A quote's file name opens its document (the open-source design).
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Source, sourceHref } from "../src/Source.tsx";

const place = { file: "Policy.pdf", file_id: 7, page: 3, offline: false, where: "p. 3" };
const win = window as unknown as { HomeDocsApp?: { open: (id: string) => void } };
afterEach(() => {
  delete win.HomeDocsApp;
});

test("a PDF opens at the quoted page; other kinds, and a PDF without a page, at the start", () => {
  expect(sourceHref(place)).toBe("/api/file/7#page=3");
  expect(sourceHref({ ...place, page: null })).toBe("/api/file/7");
  expect(sourceHref({ ...place, file: "Lease.docx" })).toBe("/api/file/7");
});

test("the name is a link to its document, in a new tab, with where in it after", () => {
  render(<Source place={place} />);
  const link = screen.getByRole("link", { name: "Policy.pdf" });
  expect(link).toHaveAttribute("href", "/api/file/7#page=3");
  expect(link).toHaveAttribute("target", "_blank");
  expect(screen.getByText(", p. 3")).toBeInTheDocument();
});

test("a document on a drive that isn't connected says so, without a link", () => {
  render(<Source place={{ ...place, offline: true }} />);
  expect(screen.queryByRole("link")).toBeNull();
  expect(screen.getByText(/Policy\.pdf, p\. 3 \(on a drive that isn't connected\)/)).toBeInTheDocument();
});

test("in the HomeDocs app, the app opens it in the phone's own app", async () => {
  const open = vi.fn();
  win.HomeDocsApp = { open };
  render(<Source place={place} />);
  await userEvent.click(screen.getByRole("link", { name: "Policy.pdf" }));
  expect(open).toHaveBeenCalledWith("7");
});
