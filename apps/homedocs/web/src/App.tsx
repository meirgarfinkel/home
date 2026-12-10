// SPDX-License-Identifier: AGPL-3.0-or-later
// HomeDocs' page, laid out as HomePix's: the bar on top (the logo, which goes home, and the ☰ menu), the page
// under it. Ask is home; Add documents, Library, Settings and (on the computer) Use on your phone are in the
// menu. Each page has its own address, so a phone's back button goes back a page.
import { Bar, buzz, Menu, Pebble } from "@home/design";
import { Menu as MenuIcon } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Add } from "./Add.tsx";
import { Ask } from "./Ask.tsx";
import { getMe, getStatus, type Me, type Status } from "./api.ts";
import { FirstRun } from "./FirstRun.tsx";
import { Library } from "./Library.tsx";
import { Phone } from "./Phone.tsx";
import { Settings } from "./Settings.tsx";

type Page = "ask" | "add" | "library" | "settings" | "phone";
const PATHS: Record<Page, string> = {
  ask: "/",
  add: "/add",
  library: "/library",
  settings: "/settings",
  phone: "/phone",
};
const TITLES: Record<Page, string> = {
  ask: "HomeDocs",
  add: "Add documents",
  library: "Library",
  settings: "Settings",
  phone: "Use on your phone",
};

function pageAt(path: string): Page {
  const found = (Object.keys(PATHS) as Page[]).find((p) => PATHS[p] === path);
  return found ?? "ask";
}

/** The page the address shows, and a way to go to another (pushed, so Back works). */
function usePage(): [Page, (next: Page) => void] {
  const [page, setPage] = useState<Page>(() => pageAt(window.location.pathname));
  useEffect(() => {
    const onPop = () => setPage(pageAt(window.location.pathname));
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);
  const go = useCallback((next: Page) => {
    if (PATHS[next] !== window.location.pathname) window.history.pushState(null, "", PATHS[next]);
    setPage(next);
  }, []);
  return [page, go];
}

export function App() {
  const [status, setStatus] = useState<Status | null>(null);
  const [me, setMe] = useState<Me | null>(null);
  const [page, go] = usePage();

  useEffect(() => {
    getStatus()
      .then(setStatus)
      .catch(() => setStatus({ first_run_done: true, tailnet_url: null }));
    getMe()
      .then(setMe)
      .catch(() => setMe({ kind: "owner" }));
  }, []);

  if (!status || !me) return null;
  const owner = me.kind === "owner";
  if (!status.first_run_done && owner) {
    return <FirstRun onDone={() => setStatus({ ...status, first_run_done: true })} />;
  }

  const places = [
    { id: "add", label: "Add documents" },
    { id: "library", label: "Library" },
    { id: "settings", label: "Settings" },
    ...(owner ? [{ id: "phone", label: "Use on your phone" }] : []),
  ];
  return (
    <div className="hd-page">
      <Bar label="HomeDocs">
        <button
          type="button"
          className="hd-home"
          aria-label="HomeDocs"
          onPointerDown={() => buzz()}
          onClick={() => go("ask")}
        >
          <img src="/homedocs-icon.svg" alt="" width={40} height={40} />
        </button>
        <h1 className="hd-bar-title">{TITLES[page]}</h1>
        <span className="hd-bar-end">
          <Menu
            label="HomeDocs menu"
            trigger={<Pebble label="Menu" icon={<MenuIcon />} />}
            items={places}
            onAction={(id) => go(id as Page)}
          />
        </span>
      </Bar>
      <main className="hd-main">
        {page === "ask" && <Ask onAdd={() => go("add")} />}
        {page === "add" && <Add />}
        {page === "library" && <Library />}
        {page === "settings" && <Settings owner={owner} />}
        {page === "phone" && owner && <Phone />}
      </main>
    </div>
  );
}
