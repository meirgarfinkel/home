// SPDX-License-Identifier: AGPL-3.0-or-later
// HomePix's page: the timeline (phase 3), Settings, and on the computer itself, Use on your phone.
import { Bar } from "@home/design";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { getItem, getMe, type LastChange, lastChange, type Me, redoChange, undoChange } from "./api.ts";
import { HomeButton, logo } from "./Logo.tsx";
import { Phone } from "./Phone.tsx";
import { SearchBox } from "./search/SearchBox.tsx";
import { SearchPage } from "./search/SearchPage.tsx";
import { useSearch } from "./search/useSearch.ts";
import { Settings } from "./settings/Settings.tsx";
import { AppMenu } from "./timeline/AppMenu.tsx";
import { SizeButtons } from "./timeline/SizeButtons.tsx";
import { TimelineView } from "./timeline/Timeline.tsx";
import { useCols } from "./timeline/useCols.ts";
import { useTimeline } from "./timeline/useTimeline.ts";
import { useTouch } from "./useTouch.ts";
import type { Place } from "./viewer/useItems.ts";
import { Viewer } from "./viewer/Viewer.tsx";

const here = () => window.location.pathname + window.location.search;

/** Where the page is: the path, and the address's query (a search's words). */
function usePath(): [string, URLSearchParams, (path: string, state?: unknown) => void] {
  const [loc, setPath] = useState(here);
  useEffect(() => {
    const onPop = () => setPath(here());
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);
  const go = useCallback((next: string, state: unknown = null) => {
    window.history.pushState(state, "", next);
    setPath(next);
  }, []);
  const at = loc.indexOf("?");
  const params = useMemo(() => new URLSearchParams(at < 0 ? "" : loc.slice(at)), [loc, at]);
  return [at < 0 ? loc : loc.slice(0, at), params, go];
}

export function App() {
  const [me, setMe] = useState<Me | null>(null);
  const [failed, setFailed] = useState(false);
  const [path, params, go] = usePath();
  const timeline = useTimeline();
  const touch = useTouch();
  const [fieldOpen, setFieldOpen] = useState(false); // the search field, open (on a phone: in − and +'s place)
  // A search (/search?q=...): its results, also walked by the viewer opened from them.
  const onSearch = path === "/search";
  const searchQ = onSearch
    ? params.get("q") || null
    : path.startsWith("/photo/")
      ? ((window.history.state as { search?: string } | null)?.search ?? null)
      : null;
  const found = useSearch(searchQ, timeline.data?.thumbs);
  // (the same words again: asked again, so a search HomePix didn't answer can be retried)
  const searchFor = (q: string) =>
    onSearch && q === searchQ ? found.refresh() : go(`/search?q=${encodeURIComponent(q)}`);
  useEffect(() => {
    getMe()
      .then(setMe)
      .catch(() => setFailed(true));
  }, []);

  // The viewer: /photo/<id>, over the timeline. The month comes with the click, or from the item itself when
  // the address is opened directly (a reload, a shared link).
  const photoId = /^\/photo\/(\d+)$/.exec(path)?.[1];
  const [viewing, setViewing] = useState<Place | null>(null);
  // the last photo seen in the viewer: on closing, the timeline shows it (not the one it was opened on)
  const lastSeen = useRef<Place | null>(null);
  const [reveal, setReveal] = useState<Place | null>(null);
  useEffect(() => {
    if (viewing) lastSeen.current = viewing;
  }, [viewing]);
  const opened = useRef(false); // the viewer was opened from the timeline (so Back is the browser's back)
  const [cols, setCols] = useCols(window.innerWidth, !viewing);
  useEffect(() => {
    if (!photoId) {
      if (lastSeen.current) setReveal(lastSeen.current);
      lastSeen.current = null;
      setViewing(null);
      return;
    }
    const id = Number(photoId);
    const month = (window.history.state as { month?: string } | null)?.month;
    if (month) setViewing({ id, month });
    else
      getItem(id)
        .then((it) => it.taken && setViewing({ id, month: it.taken.slice(0, 7) }))
        .catch(() => go("/"));
  }, [photoId, go]);
  const openPhoto = (p: Place) => {
    opened.current = true;
    go(`/photo/${p.id}`, onSearch && searchQ ? { month: p.month, search: searchQ } : { month: p.month });
  };
  const moveTo = (p: Place) => {
    window.history.replaceState(
      searchQ ? { month: p.month, search: searchQ } : { month: p.month },
      "",
      `/photo/${p.id}`,
    );
    setViewing(p);
  };
  const closePhoto = () => {
    if (opened.current) {
      opened.current = false;
      window.history.back();
    } else go(searchQ ? `/search?q=${encodeURIComponent(searchQ)}` : "/");
  };

  // The last change to files (shown in the menu with Undo): after each one made here, and every 15 s.
  const [change, setChange] = useState<LastChange | null>(null);
  const reloadChange = useCallback(() => {
    lastChange()
      .then(setChange)
      .catch(() => {});
  }, []);
  useEffect(() => {
    reloadChange();
    const timer = setInterval(reloadChange, 15000);
    return () => clearInterval(timer);
  }, [reloadChange]);
  const afterChange = (done: Promise<void>) =>
    done
      .catch(() => {})
      .finally(() => {
        timeline.refresh();
        reloadChange();
      });

  const onPhone = me?.kind === "owner" && path === "/phone";
  const onSettings = path === "/settings";
  const aside = onPhone || onSettings; // a page of its own, with the logo as home
  return (
    <div className="hp-page">
      <Bar label="HomePix">
        {aside ? (
          <>
            {/* a page of its own: the logo (home; a phone's own back works too), its title in the middle, the menu */}
            <span className="hp-bar-start">
              <HomeButton onPress={() => go("/")} />
            </span>
            <h1 className="hp-bar-title">{onPhone ? "Use on your phone" : "Settings"}</h1>
          </>
        ) : (
          <>
            {onSearch ? (
              <HomeButton onPress={() => go("/")} />
            ) : (
              <img className="hp-logo" src={logo} alt="HomePix" width={40} height={40} />
            )}
            {me && (
              <SearchBox
                touch={touch}
                value={onSearch ? (searchQ ?? "") : ""}
                onSearch={searchFor}
                onOpen={setFieldOpen}
                onEmpty={() => onSearch && go("/")}
              />
            )}
          </>
        )}
        <span className={aside ? "hp-bar-end hp-bar-side" : "hp-bar-end"}>
          {/* (on a phone the open search field takes their room: pinching sizes the grid) */}
          {me && !aside && !(touch && fieldOpen) && <SizeButtons cols={cols} onChange={setCols} />}
          {me && timeline.data && (
            <AppMenu
              status={timeline.data.status}
              owner={me.kind === "owner"}
              change={change}
              onSettings={() => go("/settings")}
              onPhone={() => go("/phone")}
              onUndo={() => afterChange(undoChange())}
              onRedo={() => afterChange(redoChange())}
            />
          )}
        </span>
      </Bar>
      {failed && <p>HomePix isn't answering. Check that it's running on its computer, then reload this page.</p>}
      {me &&
        (onPhone ? (
          <Phone />
        ) : onSettings ? (
          <Settings me={me} onChanged={timeline.refresh} />
        ) : onSearch && searchQ ? (
          <SearchPage
            me={me}
            cols={cols}
            found={found}
            q={searchQ}
            onSearch={searchFor}
            onOpen={openPhoto}
            covered={!!viewing}
            reveal={reveal}
          />
        ) : (
          <TimelineView
            me={me}
            cols={cols}
            timeline={timeline}
            onOpen={openPhoto}
            covered={!!viewing}
            reveal={reveal}
          />
        ))}
      {me && viewing && timeline.data && (!searchQ || found.data) && (
        <Viewer
          owner={me.kind === "owner"}
          timeline={searchQ ? found : timeline}
          at={viewing}
          onGo={moveTo}
          onClose={closePhoto}
          onChanged={reloadChange}
        />
      )}
    </div>
  );
}
