// SPDX-License-Identifier: AGPL-3.0-or-later
// HomePix's page: the timeline (phase 3), and on the computer itself, Use on your phone.
import { Bar, Button, Dialog } from "@home/design";
import { useCallback, useEffect, useRef, useState } from "react";
import {
  getItem,
  getLibraries,
  getMe,
  type LastChange,
  type LibraryFolder,
  lastChange,
  type Me,
  pickFolder,
  redoChange,
  removeLibrary,
  undoChange,
} from "./api.ts";
import { Phone } from "./Phone.tsx";
import { AppMenu } from "./timeline/AppMenu.tsx";
import { addFolderMessage } from "./timeline/addFolder.ts";
import { photos } from "./timeline/format.ts";
import { SizeButtons } from "./timeline/SizeButtons.tsx";
import { TimelineView } from "./timeline/Timeline.tsx";
import { useCols } from "./timeline/useCols.ts";
import { useTimeline } from "./timeline/useTimeline.ts";
import type { Place } from "./viewer/useItems.ts";
import { Viewer } from "./viewer/Viewer.tsx";

function usePath(): [string, (path: string, state?: unknown) => void] {
  const [path, setPath] = useState(window.location.pathname);
  useEffect(() => {
    const onPop = () => setPath(window.location.pathname);
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);
  const go = useCallback((next: string, state: unknown = null) => {
    window.history.pushState(state, "", next);
    setPath(next);
  }, []);
  return [path, go];
}

export function App() {
  const [me, setMe] = useState<Me | null>(null);
  const [failed, setFailed] = useState(false);
  const [path, go] = usePath();
  const timeline = useTimeline();
  const [said, setSaid] = useState<string | null>(null);

  // the library's folders, for Remove in the menu (the owner's): loaded at start and after Add or Remove
  const [folders, setFolders] = useState<LibraryFolder[]>([]);
  const reloadFolders = useCallback(() => {
    getLibraries()
      .then(setFolders)
      .catch(() => {});
  }, []);
  useEffect(() => reloadFolders(), [reloadFolders]);

  // Remove asks first (re-adding a big folder means reading it all again); the files themselves stay
  const [removing, setRemoving] = useState<{ folder: LibraryFolder; failed: boolean } | null>(null);
  const confirmRemove = async () => {
    if (!removing) return;
    try {
      await removeLibrary(removing.folder.id);
      setRemoving(null);
      timeline.refresh();
      reloadFolders();
    } catch {
      setRemoving({ ...removing, failed: true });
    }
  };

  const addFolder = async () => {
    try {
      const r = await pickFolder();
      if (r.result === "added") {
        timeline.refresh();
        reloadFolders();
      }
      setSaid(addFolderMessage(r));
    } catch {
      setSaid("HomePix couldn't open the folder window.");
    }
  };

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
    go(`/photo/${p.id}`, { month: p.month });
  };
  const moveTo = (p: Place) => {
    window.history.replaceState({ month: p.month }, "", `/photo/${p.id}`);
    setViewing(p);
  };
  const closePhoto = () => {
    if (opened.current) {
      opened.current = false;
      window.history.back();
    } else go("/");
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
  return (
    <div className="hp-page">
      <Bar label="HomePix">
        <span className="hp-name">HomePix</span>
        <span className="hp-bar-end">
          {me && !onPhone && <SizeButtons cols={cols} onChange={setCols} />}
          {onPhone && <Button onPress={() => go("/")}>Back</Button>}
          {me && timeline.data && (
            <AppMenu
              status={timeline.data.status}
              owner={me.kind === "owner"}
              change={change}
              folders={folders}
              onRemove={(id) => {
                const folder = folders.find((f) => f.id === id);
                if (folder) setRemoving({ folder, failed: false });
              }}
              onAdd={addFolder}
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
      {me && viewing && timeline.data && (
        <Viewer
          owner={me.kind === "owner"}
          timeline={timeline}
          at={viewing}
          onGo={moveTo}
          onClose={closePhoto}
          onChanged={reloadChange}
        />
      )}
      <Dialog
        title="Add folder"
        isOpen={said !== null}
        onOpenChange={(open) => !open && setSaid(null)}
        actions={
          <Button variant="primary" onPress={() => setSaid(null)}>
            OK
          </Button>
        }
      >
        {said}
      </Dialog>
      <Dialog
        title={removing ? `Remove “${removing.folder.label}”?` : ""}
        isOpen={removing !== null}
        onOpenChange={(open) => !open && setRemoving(null)}
        actions={
          <>
            <Button onPress={() => setRemoving(null)}>Cancel</Button>
            <Button variant="primary" onPress={confirmRemove}>
              Remove
            </Button>
          </>
        }
      >
        {removing && (
          <>
            <p>
              HomePix will forget this folder and its {photos(removing.folder.count)}. The files stay where they are;
              Add folder brings them back.
            </p>
            {removing.failed && <p>HomePix couldn't remove the folder. Try again.</p>}
          </>
        )}
      </Dialog>
    </div>
  );
}
