// SPDX-License-Identifier: AGPL-3.0-or-later
// HomePix's page: the timeline (phase 3), Settings, and on the computer itself, Use on your phone.
import { Bar, getSetup, Setup } from "@home/design";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  type DupCopy,
  type Face,
  getClutterPhotos,
  getDuplicatePhotos,
  getItem,
  getMe,
  getPersonPhotos,
  getPhone,
  type LastChange,
  lastChange,
  type Me,
  redoChange,
  setAutoStart,
  undoChange,
} from "./api.ts";
import { DeclutterPage } from "./declutter/DeclutterPage.tsx";
import { DuplicatesPage } from "./duplicates/DuplicatesPage.tsx";
import { HomeButton, logo } from "./Logo.tsx";
import { FacesPage } from "./people/FacesPage.tsx";
import { PeoplePage } from "./people/PeoplePage.tsx";
import { PersonPage } from "./people/PersonPage.tsx";
import { WhoPage } from "./people/WhoPage.tsx";
import "./people/people.css";
import { Phone } from "./Phone.tsx";
import { SearchBox } from "./search/SearchBox.tsx";
import { SearchPage } from "./search/SearchPage.tsx";
import { useGroups } from "./search/useGroups.ts";
import { useSearch } from "./search/useSearch.ts";
import { Settings } from "./settings/Settings.tsx";
import { YourPhotos } from "./setup/YourPhotos.tsx";
import { AppMenu } from "./timeline/AppMenu.tsx";
import { OrganizeDialog } from "./timeline/OrganizeDialog.tsx";
import { SelectionBar } from "./timeline/SelectionBar.tsx";
import { SizeButtons } from "./timeline/SizeButtons.tsx";
import { SelectionProvider, useSelection } from "./timeline/selection.tsx";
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
  // A fresh install opens into the setup, on the computer only, until it's finished (home_core.setup). If either
  // can't be asked, the app shows: the setup never stands in the way.
  const [setup, setSetup] = useState<"asking" | "show" | "done">("asking");
  useEffect(() => {
    Promise.all([getMe(), getSetup()])
      .then(([me, s]) => setSetup(me.kind === "owner" && !s.finished ? "show" : "done"))
      .catch(() => setSetup("done"));
  }, []);
  if (setup === "asking") return null;
  if (setup === "show") {
    return (
      <Setup
        app="HomePix"
        icon={logo}
        setAutoStart={setAutoStart}
        getPhone={getPhone}
        lastTitle="Your photos"
        onFinished={() => setSetup("done")}
      >
        {(finish) => <YourPhotos finish={finish} />}
      </Setup>
    );
  }
  return (
    <SelectionProvider>
      <Page />
    </SelectionProvider>
  );
}

function Page() {
  const [me, setMe] = useState<Me | null>(null);
  const [failed, setFailed] = useState(false);
  const [path, params, go] = usePath();
  const timeline = useTimeline();
  const touch = useTouch();
  const [organizing, setOrganizing] = useState(false); // Organize library's preview, open
  const selection = useSelection(); // photos selected in the grid: the selection bar takes the top bar's place
  const [said, setSaid] = useState<string | null>(null); // what an action on them couldn't do, in words
  // biome-ignore lint/correctness/useExhaustiveDependencies: leaving the page clears the selection
  useEffect(() => selection.clear(), [path]);
  useEffect(() => {
    if (!said) return;
    const t = setTimeout(() => setSaid(null), 6000);
    return () => clearTimeout(t);
  }, [said]);
  const [fieldOpen, setFieldOpen] = useState(false); // the search field, open (on a phone: in − and +'s place)
  // A search (/search?q=...): its results, also walked by the viewer opened from them.
  const onSearch = path === "/search";
  const searchQ = onSearch
    ? params.get("q") || null
    : path.startsWith("/photo/")
      ? ((window.history.state as { search?: string } | null)?.search ?? null)
      : null;
  const found = useSearch(searchQ, timeline.data?.thumbs);
  // Someone's photos (/person/<id>): also walked by the viewer opened from them.
  const personPage = /^\/person\/(\d+)$/.exec(path)?.[1];
  const personKey =
    personPage ??
    (path.startsWith("/photo/") ? ((window.history.state as { person?: string } | null)?.person ?? null) : null);
  const theirs = useGroups(personKey, (k) => getPersonPhotos(Number(k)), timeline.data?.thumbs);
  // A group of duplicates' copies, walked by the viewer opened from the Duplicates page.
  const dupKey = path.startsWith("/photo/") ? ((window.history.state as { dup?: string } | null)?.dup ?? null) : null;
  const copies = useGroups(dupKey, getDuplicatePhotos, timeline.data?.thumbs);
  // A kind of clutter's photos, walked by the viewer opened from the Declutter page.
  const junkKey = path.startsWith("/photo/")
    ? ((window.history.state as { junk?: string } | null)?.junk ?? null)
    : null;
  const clutter = useGroups(junkKey, getClutterPhotos, timeline.data?.thumbs);
  // where the viewer goes back to, and what it walks
  const listPath = searchQ
    ? `/search?q=${encodeURIComponent(searchQ)}`
    : personKey
      ? `/person/${personKey}`
      : dupKey
        ? "/duplicates"
        : junkKey
          ? "/declutter"
          : "/";
  const walking = searchQ ? found : personKey ? theirs : dupKey ? copies : junkKey ? clutter : timeline;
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
    go(`/photo/${p.id}`, {
      month: p.month,
      ...(searchQ ? { search: searchQ } : {}),
      ...(personKey ? { person: personKey } : {}),
    });
  };
  const moveTo = (p: Place) => {
    window.history.replaceState(
      {
        month: p.month,
        ...(searchQ ? { search: searchQ } : {}),
        ...(personKey ? { person: personKey } : {}),
        ...(dupKey ? { dup: dupKey, from: "/duplicates" } : {}),
        ...(junkKey ? { junk: junkKey, from: "/declutter" } : {}),
      },
      "",
      `/photo/${p.id}`,
    );
    setViewing(p);
  };
  const closePhoto = () => {
    if (opened.current) {
      opened.current = false;
      window.history.back();
    } else go(listPath);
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
  // (people pages ask again after each change, Undo and Redo included)
  const [version, setVersion] = useState(0);
  const theirsStale = useRef(false);
  const photoOpen = useRef(!!photoId); // (now, when a change finishes: not when it was asked for)
  photoOpen.current = !!photoId;
  // biome-ignore lint/correctness/useExhaustiveDependencies: on closing the photo only
  useEffect(() => {
    if (!photoId && theirsStale.current) {
      theirsStale.current = false;
      theirs.refresh();
    }
  }, [photoId]);
  const [facesName, setFacesName] = useState("");
  const afterChange = (done: Promise<unknown>) =>
    done
      .then(() => {})
      .catch(() => {})
      .finally(() => {
        timeline.refresh();
        reloadChange();
        setVersion((v) => v + 1);
        // someone's photos, asked again; while one of them is open, on closing it (a photo that's no longer
        // theirs, after Not Ann, stays on screen meanwhile)
        if (personKey && photoOpen.current) theirsStale.current = true;
        else if (personKey) theirs.refresh();
        if (dupKey) copies.refresh();
        if (junkKey) clutter.refresh();
      });

  const onPhone = me?.kind === "owner" && path === "/phone";
  // a face's photo, from the people pages: Back comes back to them
  const openFace = (face: Face) => {
    opened.current = true;
    go(`/photo/${face.item}`, { from: path });
  };
  const onSettings = path === "/settings";
  const onPeople = path === "/people";
  const onPerson = !!personPage;
  // the people page a face's photo was opened from stays under the viewer, as it was
  const under = path.startsWith("/photo/") ? ((window.history.state as { from?: string } | null)?.from ?? "") : "";
  const onWho = path === "/who" || under === "/who";
  // the Duplicates page stays under a copy opened from it, as it was
  const onDups = path === "/duplicates" || under === "/duplicates";
  const openCopy = (c: DupCopy, key: string) => {
    opened.current = true;
    go(`/photo/${c.id}`, { from: "/duplicates", dup: key, month: key });
  };
  // and the Declutter page under a photo opened from it
  const onDeclutter = path === "/declutter" || under === "/declutter";
  const openClutter = (id: number, key: string) => {
    opened.current = true;
    go(`/photo/${id}`, { from: "/declutter", junk: key, month: key });
  };
  const facesOf = /^\/person\/(\d+)\/faces$/.exec(path)?.[1] ?? /^\/person\/(\d+)\/faces$/.exec(under)?.[1];
  // a page of its own, with the logo as home
  const aside = onPhone || onSettings || onPeople || onPerson || onWho || !!facesOf || onDups || onDeclutter;
  const title = onPhone
    ? "Use on your phone"
    : onSettings
      ? "Settings"
      : onPeople
        ? "People"
        : onWho
          ? "Who is this?"
          : onDups
            ? "Duplicates"
            : onDeclutter
              ? "Declutter"
              : facesOf
                ? `${facesName}'s faces`
                : (theirs.result?.name ?? "");
  return (
    <div className="hp-page ds-page">
      {said && (
        <p className="hp-select-note" role="alert">
          {said}
        </p>
      )}
      {selection.picked.size > 0 ? (
        <SelectionBar picked={selection.picked} onClear={selection.clear} changed={afterChange} onSaid={setSaid} />
      ) : (
        <Bar label="HomePix">
          {aside ? (
            <>
              {/* a page of its own: the logo (home; a phone's own back works too), its title in the middle, the menu */}
              <span className="hp-bar-start">
                <HomeButton onPress={() => go("/")} />
              </span>
              <h1 className="hp-bar-title">{title}</h1>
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
            {me && (!aside || onPerson) && !(touch && fieldOpen) && <SizeButtons cols={cols} onChange={setCols} />}
            {me && timeline.data && (
              <AppMenu
                status={timeline.data.status}
                owner={me.kind === "owner"}
                change={change}
                onSettings={() => go("/settings")}
                onPhone={() => go("/phone")}
                onPeople={() => go("/people")}
                onDuplicates={() => go("/duplicates")}
                onDeclutter={() => go("/declutter")}
                onOrganize={() => setOrganizing(true)}
                onUndo={() => afterChange(undoChange())}
                onRedo={() => afterChange(redoChange())}
              />
            )}
          </span>
        </Bar>
      )}
      <OrganizeDialog isOpen={organizing} onClose={() => setOrganizing(false)} changed={afterChange} />
      {failed && <p>HomePix isn't answering. Check that it's running on its computer, then reload this page.</p>}
      {me &&
        (onPhone ? (
          <Phone />
        ) : onSettings ? (
          <Settings me={me} onChanged={timeline.refresh} />
        ) : onPeople ? (
          <PeoplePage version={version} go={go} />
        ) : onDups && timeline.data ? (
          <DuplicatesPage version={version} thumbs={timeline.data.thumbs} changed={afterChange} onOpen={openCopy} />
        ) : onDeclutter && timeline.data ? (
          <DeclutterPage version={version} thumbs={timeline.data.thumbs} changed={afterChange} onOpen={openClutter} />
        ) : onWho ? (
          <WhoPage version={version} changed={afterChange} onOpen={openFace} />
        ) : facesOf ? (
          <FacesPage
            id={Number(facesOf)}
            version={version}
            changed={afterChange}
            onOpen={openFace}
            onName={setFacesName}
          />
        ) : onPerson ? (
          <PersonPage
            me={me}
            id={Number(personPage)}
            cols={cols}
            found={theirs}
            version={version}
            go={go}
            changed={afterChange}
            onOpen={openPhoto}
            covered={!!viewing}
            reveal={reveal}
          />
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
      {me && viewing && timeline.data && walking.data && (
        <Viewer
          owner={me.kind === "owner"}
          timeline={walking}
          at={viewing}
          onGo={moveTo}
          onClose={closePhoto}
          onChanged={reloadChange}
          version={version}
          onPeopleChange={afterChange}
          onPerson={(id) => go(`/person/${id}`)}
        />
      )}
    </div>
  );
}
