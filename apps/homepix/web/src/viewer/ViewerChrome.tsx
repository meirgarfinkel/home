// SPDX-License-Identifier: AGPL-3.0-or-later
// What's around the photo (the owner's design). On the computer: a small rounded bar at the top right with
// Back, Info and ☰; it fades when the mouse is still, and Info opens a panel on the right beneath it (the bar
// stays as it is). On a phone: a white back arrow; along the bottom, Share and Delete as icons alone, no words
// (the owner: "bottom row like google photos, and only icons"); the info comes up from the bottom on a swipe up
// and goes away with a swipe down on it (or a tap on the photo). On both, the day it was taken at the top in the
// middle as plain text ("Dec 2, 2026", like Google Photos'; the owner's words), fading with the computer's bar,
// and gone while the info, which has the date, is open (the owner's words).
import { Bar, Button, Menu, Pebble } from "@home/design";
import { useGesture } from "@use-gesture/react";
import { ArrowLeft, Info, Menu as MenuIcon, RotateCw, ScanFace, Share2, Trash2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { Face, ItemInfo } from "../api.ts";
import { length } from "../timeline/format.ts";
import { canShare, share } from "./share.ts";
import { dragOutcome } from "./zoom.ts";

type Props = {
  touch: boolean;
  idle: boolean;
  infoOpen: boolean;
  owner: boolean;
  info: ItemInfo | null;
  onBack: () => void;
  onToggleInfo: () => void;
  onOpenElsewhere: () => void;
  onShowInFolder: () => void;
  onDelete: () => void; // to the Trash (undoable from the app's menu)
  onRotate?: () => void; // a quarter turn clockwise (offered when info.canRotate; undoable from the app's menu)
  faces?: Face[]; // the faces in the photo (its people are listed in the info)
  onToggleFaces?: (() => void) | null; // the boxes on the faces, on or off (null: a video, which has none)
  onPerson?: (id: number) => void; // a name in the info: their page
};

export function ViewerChrome(props: Props) {
  const {
    touch,
    idle,
    infoOpen,
    info,
    onBack,
    onToggleInfo,
    faces = [],
    onToggleFaces = null,
    onPerson = () => {},
  } = props;
  // Listened to once (see VideoPlayer): a listener swapped on every redraw misses the key that wakes the bar.
  const toggleInfo = useRef(onToggleInfo);
  toggleInfo.current = onToggleInfo;
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (!e.ctrlKey && !e.metaKey && !e.altKey && (e.key === "i" || e.key === "I")) toggleInfo.current();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const top = infoOpen ? null : (
    <p className={touch || !idle ? "hp-viewer-day" : "hp-viewer-day is-hidden"}>{day(info)}</p>
  );
  if (touch) {
    return (
      <>
        {top}
        <button type="button" className="hp-viewer-back" aria-label="Back" onClick={onBack}>
          <ArrowLeft />
        </button>
        {!infoOpen && (
          <PhoneActions info={info} onDelete={props.onDelete} onRotate={props.onRotate} onToggleFaces={onToggleFaces} />
        )}
        {infoOpen && info && (
          <Sheet onDown={onToggleInfo}>
            <InfoList info={info} faces={faces} onPerson={onPerson} />
          </Sheet>
        )}
      </>
    );
  }
  return (
    <>
      {top}
      {infoOpen && info && (
        <aside className="hp-info" aria-label="Info">
          <InfoList info={info} faces={faces} onPerson={onPerson} />
        </aside>
      )}
      <div className={idle && !infoOpen ? "hp-viewer-bar is-hidden" : "hp-viewer-bar"}>
        <Bar label="Photo">
          <Pebble label="Back" icon={<ArrowLeft />} onPress={onBack} />
          <Pebble label="Info" icon={<Info />} onPress={onToggleInfo} />
          {onToggleFaces && <Pebble label="Faces" icon={<ScanFace />} onPress={onToggleFaces} />}
          <ViewerMenu {...props} />
        </Bar>
      </div>
    </>
  );
}

/** Share's own words and second tap (a slow download in a phone's browser), wherever Share is. */
function useSharing(info: ItemInfo | null) {
  const [said, setSaid] = useState<string | null>(null);
  const [again, setAgain] = useState<(() => Promise<string | null>) | null>(null); // (a share needing a new tap)
  useEffect(() => {
    if (!said) return;
    const t = setTimeout(() => setSaid(null), 4000);
    return () => clearTimeout(t);
  }, [said]);
  const [getting, setGetting] = useState(false); // the photo coming to the phone before the share menu opens
  const start = () => {
    if (!info) return;
    const app = typeof (window as { HomePixApp?: { share?: unknown } }).HomePixApp?.share === "function";
    if (!app) setGetting(true); // (the HomePix app says so itself)
    share(info)
      .then((r) => (typeof r === "function" ? setAgain(() => r) : setSaid(r)))
      .finally(() => setGetting(false));
  };
  const notes = (
    <>
      {getting && (
        <p className="hp-viewer-said" role="status">
          Getting the photo…
        </p>
      )}
      {said && (
        <p className="hp-viewer-said" role="status">
          {said}
        </p>
      )}
      {again && (
        <p className="hp-viewer-said" role="status">
          It's ready.{" "}
          <Button
            onClick={() => {
              setAgain(null);
              again().then(setSaid);
            }}
          >
            Share now
          </Button>
        </p>
      )}
    </>
  );
  return { start, notes };
}

/** The phone's row along the bottom: icons only (each named for screen readers, no tooltip). */
function PhoneActions({
  info,
  onDelete,
  onRotate,
  onToggleFaces,
}: {
  info: ItemInfo | null;
  onDelete: () => void;
  onRotate?: () => void;
  onToggleFaces: (() => void) | null;
}) {
  const sharing = useSharing(info);
  return (
    <>
      <div className="hp-viewer-actions">
        {onToggleFaces && (
          <button type="button" aria-label="Faces" onClick={onToggleFaces}>
            <ScanFace />
          </button>
        )}
        {canShare() && (
          <button type="button" aria-label="Share" onClick={sharing.start}>
            <Share2 />
          </button>
        )}
        {info?.canRotate && onRotate && (
          <button type="button" aria-label="Rotate" onClick={onRotate}>
            <RotateCw />
          </button>
        )}
        <button type="button" aria-label="Delete" onClick={onDelete}>
          <Trash2 />
        </button>
      </div>
      {sharing.notes}
    </>
  );
}

function ViewerMenu({ owner, info, onOpenElsewhere, onShowInFolder, onDelete, onRotate }: Props) {
  const sharing = useSharing(info);
  const items = [
    ...(canShare() ? [{ id: "share", label: "Share" }] : []),
    ...(owner
      ? [
          { id: "open", label: "Open in another app" },
          { id: "show", label: "Show in folder" },
        ]
      : []),
    ...(info?.canRotate && onRotate ? [{ id: "rotate", label: "Rotate" }] : []),
    { id: "download", label: "Download" },
    { id: "delete", label: "Delete" },
  ];
  return (
    <>
      <Menu
        label="Photo menu"
        trigger={<Pebble label="Menu" icon={<MenuIcon />} />}
        items={items}
        onAction={(id) => {
          if (id === "share") sharing.start();
          else if (id === "delete") onDelete();
          else if (id === "rotate") onRotate?.();
          else if (id === "open") onOpenElsewhere();
          else if (id === "show") onShowInFolder();
          else if (id === "download" && info) {
            const a = document.createElement("a");
            a.href = `/media/${info.id}/download`;
            a.download = "";
            a.click();
          }
        }}
      />
      {sharing.notes}
    </>
  );
}

/** The day at the top, as plain text: "Dec 2, 2026" (nothing until the item's info has come). */
function day(info: ItemInfo | null): string {
  if (!info) return "";
  if (!info.taken) return "No date";
  return new Date(info.taken.replace(" ", "T")).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

function when(taken: string | null): string {
  if (!taken) return "No date";
  const d = new Date(taken.replace(" ", "T"));
  const day = d.toLocaleString("en-GB", { day: "numeric", month: "long", year: "numeric" });
  const time = d.toLocaleString("en-GB", { hour: "2-digit", minute: "2-digit", hour12: false });
  return `${day} · ${time}`;
}

/** Each fact as a line of visible text with its meaning below (PIX-2.9; no hover tips). */
function InfoList({ info, faces, onPerson }: { info: ItemInfo; faces: Face[]; onPerson: (id: number) => void }) {
  const rows: [string, string][] = [[when(info.taken), info.dateSource]];
  const people = new Map<number, string>();
  for (const f of faces) if (f.person !== null && f.name) people.set(f.person, f.name);
  const named = [...people].sort((a, b) => a[1].localeCompare(b[1]));
  if (info.camera) rows.push([info.camera, "Camera"]);
  if (info.lens) rows.push([info.lens, "Lens"]);
  if (info.exposure) rows.push([info.exposure, "Exposure"]);
  const dims = info.dimensions
    ? `${info.dimensions[0].toLocaleString("en-US")} × ${info.dimensions[1].toLocaleString("en-US")} · `
    : "";
  rows.push([`${dims}${info.size}`, "Size"]);
  if (info.duration) rows.push([length(info.duration), "Length"]);
  if (info.gps) rows.push([`${info.gps[0]}, ${info.gps[1]}`, "Where it was taken"]);
  rows.push([`${info.library} · ${info.path}`, "Where the file is"]);
  return (
    <dl className="hp-info__list">
      {info.offline && <p className="hp-muted">This photo's drive is unplugged.</p>}
      {rows.slice(0, 1).map(([value, label]) => (
        <div key={label}>
          <dt>{value}</dt>
          <dd>{label}</dd>
        </div>
      ))}
      {named.length > 0 && (
        <div className="hp-info__people">
          <dt>
            {named.map(([id, name], i) => (
              <span key={id}>
                {i > 0 && ", "}
                <a
                  href={`/person/${id}`}
                  onClick={(e) => {
                    e.preventDefault();
                    onPerson(id);
                  }}
                >
                  {name}
                </a>
              </span>
            ))}
          </dt>
          <dd>People</dd>
        </div>
      )}
      {rows.slice(1).map(([value, label]) => (
        <div key={label}>
          <dt>{value}</dt>
          <dd>{label}</dd>
        </div>
      ))}
    </dl>
  );
}

/** The phone's info sheet: a swipe down on it puts it away, as a swipe down on the photo does (the owner: "from
 * anywhere"). The sheet scrolls, so on a phone the browser takes the finger's pointer events to scroll it (a
 * pointercancel): a finger is followed by its touch events, which go on to the end. Begun with the sheet scrolled
 * down, the finger scrolls it back up and nothing more. A mouse goes by its pointer events. */
function Sheet({ onDown, children }: { onDown: () => void; children: React.ReactNode }) {
  const ref = useRef<HTMLElement>(null);
  const atTop = () => (ref.current?.scrollTop ?? 0) <= 0;
  const finger = useRef<{ x: number; y: number; top: boolean } | null>(null);
  const mouseTop = useRef(true);
  useGesture(
    {
      onDrag: ({ movement, first, last, tap, event }) => {
        if ((event as PointerEvent).pointerType === "touch") return; // (its touch events, below)
        if (first) mouseTop.current = atTop();
        if (last && !tap && mouseTop.current && dragOutcome(movement, 1) === "down") onDown();
      },
    },
    { target: ref, drag: { filterTaps: true } },
  );
  return (
    <aside
      ref={ref}
      className="hp-sheet"
      aria-label="Info"
      onTouchStart={(e) => {
        const t = e.touches[0];
        finger.current = e.touches.length === 1 && t ? { x: t.clientX, y: t.clientY, top: atTop() } : null;
      }}
      onTouchEnd={(e) => {
        const f = finger.current;
        const t = e.changedTouches[0];
        finger.current = null;
        if (f?.top && t && dragOutcome([t.clientX - f.x, t.clientY - f.y], 1) === "down") onDown();
      }}
      onTouchCancel={() => {
        finger.current = null;
      }}
    >
      {children}
    </aside>
  );
}
