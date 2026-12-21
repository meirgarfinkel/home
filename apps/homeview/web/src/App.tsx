// SPDX-License-Identifier: AGPL-3.0-or-later
// HomeView's page, laid out as HomePix's and HomeDocs': the bar on top (the logo, which goes home, the camera's
// name, and the ☰ menu), the page under it. The viewer is home; Settings and (on the computer) Use on your phone
// are in the menu. Each page has its own address, so a phone's back button goes back a page.
import { Bar, buzz, Setup as FirstSetup, getSetup, Menu, Pebble } from "@home/design";
import { Menu as MenuIcon } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { type Camera, getMe, getPhone, getSettings, type Me, removeCamera, setStartWithComputer } from "./api.ts";
import { Phone } from "./Phone.tsx";
import { Settings } from "./Settings.tsx";
import { Setup } from "./Setup.tsx";
import { Viewer } from "./Viewer.tsx";

type Page = "view" | "settings" | "phone" | "setup";
const PATHS: Record<Page, string> = { view: "/", settings: "/settings", phone: "/phone", setup: "/setup" };
const TITLES: Record<Page, string> = {
  view: "HomeView",
  settings: "Settings",
  phone: "Use on your phone",
  setup: "Set up a camera",
};

function pageAt(path: string): Page {
  return (Object.keys(PATHS) as Page[]).find((p) => PATHS[p] === path) ?? "view";
}

function usePage(): [Page, (next: Page, replace?: boolean) => void] {
  const [page, setPage] = useState<Page>(() => pageAt(window.location.pathname));
  useEffect(() => {
    const onPop = () => setPage(pageAt(window.location.pathname));
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);
  const go = useCallback((next: Page, replace = false) => {
    if (PATHS[next] !== window.location.pathname) {
      if (replace) window.history.replaceState(null, "", PATHS[next]);
      else window.history.pushState(null, "", PATHS[next]);
    }
    setPage(next);
  }, []);
  return [page, go];
}

export function App() {
  const [cameras, setCameras] = useState<Camera[] | null>(null);
  const [me, setMe] = useState<Me | null>(null);
  const [setupDone, setSetupDone] = useState<boolean | null>(null);
  const [replacing, setReplacing] = useState<string | null>(null);
  const [page, go] = usePage();

  const load = useCallback(
    () =>
      getSettings()
        .then((s) => setCameras(s.cameras))
        .catch(() => setCameras([])),
    [],
  );

  useEffect(() => {
    void load();
    getMe()
      .then(setMe)
      .catch(() => setMe({ kind: "owner" }));
    // (if it can't be asked, the app shows: the setup never stands in the way)
    getSetup()
      .then((s) => setSetupDone(s.finished))
      .catch(() => setSetupDone(true));
  }, [load]);

  if (!cameras || !me || setupDone === null) return null;
  const owner = me.kind === "owner";
  if (owner && !setupDone) {
    // A fresh install's setup (home_core.setup): Auto start, Tailscale, then the camera.
    return (
      <FirstSetup
        app="HomeView"
        icon="/homeview-icon.svg"
        setAutoStart={setStartWithComputer}
        getPhone={getPhone}
        lastTitle="Your camera"
        onFinished={() => setSetupDone(true)}
      >
        {(finish) => (
          <Setup
            first
            onDone={async () => {
              await load();
              await finish();
            }}
          />
        )}
      </FirstSetup>
    );
  }
  const camera = cameras[0];

  async function setUp() {
    // Change camera: a new camera goes first, and the one it replaces goes (Cancel leaves it first, and kept).
    const now = await getSettings().catch(() => null);
    if (replacing && now && now.cameras[0]?.id !== replacing) await removeCamera(replacing).catch(() => undefined);
    setReplacing(null);
    await load();
    go("view", true);
  }

  const first = !camera;
  const showSetup = owner && (first || page === "setup");
  const places = [
    { id: "settings", label: "Settings" },
    ...(owner ? [{ id: "phone", label: "Use on your phone" }] : []),
  ];
  const title = page === "view" && camera ? camera.name : showSetup ? TITLES.setup : TITLES[page];
  return (
    <div className="hv-page ds-page" data-page={showSetup ? "setup" : page}>
      <Bar label="HomeView">
        {/* the logo (home) and the menu take equal room on each side, so the title sits in the middle */}
        <span className="hv-bar-start">
          <button
            type="button"
            className="hv-home"
            aria-label="HomeView"
            onPointerDown={() => buzz()}
            onClick={() => go("view")}
          >
            <img src="/homeview-icon.svg" alt="" width={40} height={40} />
          </button>
        </span>
        <h1 className="hv-bar-title">{title}</h1>
        <span className="hv-bar-end">
          <Menu
            label="HomeView menu"
            trigger={<Pebble label="Menu" icon={<MenuIcon />} />}
            items={places}
            onAction={(id) => go(id as Page)}
          />
        </span>
      </Bar>
      <main className={!showSetup && page === "view" && camera ? "hv-main" : "hv-main ds-column"}>
        {showSetup && <Setup first={first} onDone={setUp} />}
        {!showSetup && page === "view" && camera && <Viewer key={camera.id} camera={camera} />}
        {!showSetup && page === "view" && !camera && (
          <section className="ds-card">
            <p>HomeView has no camera yet. Set one up on the computer HomeView runs on.</p>
          </section>
        )}
        {!showSetup && page === "settings" && (
          <Settings
            owner={owner}
            onChangeCamera={() => {
              setReplacing(camera?.id ?? null);
              go("setup");
            }}
          />
        )}
        {!showSetup && page === "phone" && owner && <Phone />}
      </main>
    </div>
  );
}
