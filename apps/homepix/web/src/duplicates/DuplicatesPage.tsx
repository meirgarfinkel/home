// SPDX-License-Identifier: AGPL-3.0-or-later
// Duplicates (the duplicates design): groups of copies of one photo, the best one marked to keep. A tap keeps
// another; a double tap (or click) opens a copy in the viewer. Skip for now puts a group aside, Not duplicates
// says they aren't (undoable). The bar at the bottom moves every extra to the Trash in one go, after a preview.
import { Button } from "@home/design";
import { useCallback, useEffect, useRef, useState } from "react";
import {
  type DupCopy,
  type DupGroup,
  type Duplicates,
  getDuplicates,
  keepCopy,
  notDuplicates,
  skipGroup,
  type TimelineData,
} from "../api.ts";
import { number } from "../timeline/format.ts";
import { MoveAllDialog } from "./MoveAllDialog.tsx";
import "./duplicates.css";

const DOUBLE = 300; // ms: a second tap on the same copy within this opens it instead

type Props = {
  version: number;
  thumbs: TimelineData["thumbs"];
  changed: (done: Promise<unknown>) => Promise<void>;
  onOpen: (copy: DupCopy, group: string) => void;
};

export const plural = (n: number, one: string, many = `${one}s`) => `${number(n)} ${n === 1 ? one : many}`;

export function fileSize(bytes: number): string {
  if (bytes >= 1e9) return `${(bytes / 1e9).toFixed(1)} GB`;
  if (bytes >= 1e6) return `${(bytes / 1e6).toFixed(1)} MB`;
  return `${Math.max(1, Math.round(bytes / 1e3))} KB`;
}

const day = (taken: string | null) =>
  taken ? new Date(taken).toLocaleDateString("en-US", { day: "numeric", month: "long", year: "numeric" }) : "No date";

export function DuplicatesPage({ version, thumbs, changed, onOpen }: Props) {
  const [data, setData] = useState<Duplicates | null>(null);
  const [failed, setFailed] = useState(false);
  const [moving, setMoving] = useState(false);
  // what the last Move all left as it was (a kept copy that couldn't take its details), said until the next one
  const [left, setLeft] = useState<{ path: string; why: string }[]>([]);
  const asked = useRef(0);
  const reload = useCallback(() => {
    const n = ++asked.current;
    getDuplicates()
      .then((d) => {
        if (n === asked.current) {
          setData(d);
          setFailed(false);
        }
      })
      .catch(() => n === asked.current && setFailed(true));
  }, []);
  useEffect(() => {
    void version;
    reload();
  }, [version, reload]);

  if (failed && !data) return <p className="hp-people-note">HomePix isn't answering. Try again in a moment.</p>;
  if (!data) return <p className="hp-people-note">Looking for duplicates…</p>;

  const keep = (g: DupGroup, c: DupCopy) => {
    if (c.id === g.keep) return;
    setData((d) => d && { ...d, groups: d.groups.map((x) => (x.key === g.key ? { ...x, keep: c.id } : x)) });
    keepCopy(g.key, c.id).finally(reload);
  };
  const skip = (g: DupGroup, skipped: boolean) => {
    skipGroup(g.key, skipped).finally(reload);
  };
  const apart = (g: DupGroup) => void changed(notDuplicates([g.key]));
  // (a copy is about 160 px wide: the larger thumbnail on a sharper screen)
  const size = 160 * (window.devicePixelRatio || 1) > thumbs.sizes[0]! ? thumbs.sizes.at(-1)! : thumbs.sizes[0]!;
  const card = (g: DupGroup) => (
    <Group key={g.key} group={g} size={size} ext={thumbs.format} onKeep={keep} onOpen={onOpen}>
      {g.skipped ? (
        <Button onPress={() => skip(g, false)}>Decide now</Button>
      ) : (
        <Button onPress={() => skip(g, true)}>Skip for now</Button>
      )}
      <Button onPress={() => apart(g)}>Not duplicates</Button>
    </Group>
  );
  const { count } = data;
  const now = data.groups.filter((g) => !g.skipped);
  const later = data.groups.filter((g) => g.skipped);
  const counts = `${plural(count.groups, "group")}, ${plural(count.extras, "extra copy", "extra copies")}${
    count.skipped ? `, ${number(count.skipped)} skipped` : ""
  }`;
  return (
    <div className="hp-people">
      <div className="hp-people-head">
        <div className="hp-people-head-text">
          <p className="hp-people-sub">{counts}</p>
          {data.unchecked > 0 && (
            <p className="hp-people-sub">{`Still checking ${plural(data.unchecked, "photo")}.`}</p>
          )}
          {data.groups.length > 0 && (
            <p className="hp-people-sub">The marked copy is kept. Tap another to keep it instead.</p>
          )}
        </div>
      </div>
      <div className="hp-people-scroll">
        {left.length > 0 && (
          <div className="hp-dups-left" role="status">
            {left.map((l) => (
              <p key={l.path}>{`${l.path} was left as it was: ${l.why}`}</p>
            ))}
            <p>Undo in the menu puts everything back.</p>
          </div>
        )}
        {data.groups.length === 0 && <p className="hp-people-note">No duplicates.</p>}
        {now.map(card)}
        {later.length > 0 && (
          <section className="hp-dups-later" aria-label="Skipped for now">
            <h2 className="hp-dups-later-title">Skipped for now</h2>
            {later.map(card)}
          </section>
        )}
      </div>
      <div className="hp-dock hp-dock-row hp-dock-even hp-dock-end">
        <Button variant="primary" isDisabled={count.extras === 0} onPress={() => setMoving(true)}>
          {`Move all ${plural(count.extras, "extra")} to Trash…`}
        </Button>
      </div>
      <MoveAllDialog
        isOpen={moving}
        onClose={() => setMoving(false)}
        changed={(done) => {
          setLeft([]);
          void changed(done);
        }}
        onMoved={(result) => setLeft(result.skipped ?? [])}
      />
    </div>
  );
}

type GroupProps = {
  group: DupGroup;
  size: number;
  ext: string;
  onKeep: (g: DupGroup, c: DupCopy) => void;
  onOpen: (c: DupCopy, group: string) => void;
  children: React.ReactNode;
};

function Group({ group, size, ext, onKeep, onOpen, children }: GroupProps) {
  const keeper = group.copies.find((c) => c.id === group.keep) ?? group.copies[0]!;
  // one tap keeps, after a moment; a second on the same copy first opens it instead
  const tap = useRef<{ id: number; timer: number } | null>(null);
  useEffect(
    () => () => {
      if (tap.current) window.clearTimeout(tap.current.timer);
    },
    [],
  );
  const pressed = (c: DupCopy) => {
    if (tap.current?.id === c.id) {
      window.clearTimeout(tap.current.timer);
      tap.current = null;
      onOpen(c, group.key);
      return;
    }
    if (tap.current) window.clearTimeout(tap.current.timer);
    const t = { id: c.id, timer: 0 };
    t.timer = window.setTimeout(() => {
      tap.current = null;
      onKeep(group, c);
    }, DOUBLE);
    tap.current = t;
  };
  return (
    <fieldset
      className="hp-dups-group"
      aria-label={`${day(keeper.taken)}, ${plural(group.copies.length, "copy", "copies")}`}
    >
      <div className="hp-dups-line">
        <span className="hp-dups-when">{day(keeper.taken)}</span>
        <span className="hp-dups-how">{group.how === "exact" ? "Same file" : "Looks the same"}</span>
        <span className="hp-dups-actions">{children}</span>
      </div>
      <div className="hp-dups-copies">
        {group.copies.map((c) => {
          const kept = c.id === group.keep;
          const pixels = c.width && c.height ? `${number(c.width)} × ${number(c.height)} · ` : "";
          return (
            <button
              key={c.id}
              type="button"
              className={kept ? "hp-dups-copy hp-dups-copy--kept" : "hp-dups-copy"}
              aria-pressed={kept}
              onClick={() => pressed(c)}
            >
              <img className="hp-dups-thumb" src={`/thumbs/${c.fingerprint}-${size}.${ext}`} alt="" loading="lazy" />
              <span className={kept ? "hp-dups-mark hp-dups-mark--kept" : "hp-dups-mark"}>
                {kept ? "Keep" : "Extra"}
              </span>
              <span className="hp-dups-about">{`${pixels}${fileSize(c.size)} · ${c.path}`}</span>
            </button>
          );
        })}
      </div>
    </fieldset>
  );
}
