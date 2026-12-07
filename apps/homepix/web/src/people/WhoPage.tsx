// SPDX-License-Identifier: AGPL-3.0-or-later
// Who is this? (the old homepix's): one group of unnamed look-alike faces at a time, none ticked to start with, so
// a face is only named once it's been tapped. Right after a group is named, the faces that might be that person
// too come once, and after them those recognized as them that are least like them ("Is this Ann?"); then the
// groups again, the people in the most photos first.
import { Button } from "@home/design";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  confirmFaces,
  type Face,
  getFollowUp,
  getWho,
  hideFaces,
  likeTicked,
  nameFaces,
  type WhoGroup,
} from "../api.ts";
import { useSweep } from "../useSweep.tsx";
import { FaceGrid } from "./FaceGrid.tsx";
import { NameField } from "./NameField.tsx";

type Props = {
  version: number;
  changed: (done: Promise<unknown>) => Promise<void>;
  onOpen: (face: Face) => void;
};

const NO_ONE = "No one I know";
const plural = (n: number) => `${n.toLocaleString()} face${n === 1 ? "" : "s"}`;

export function WhoPage({ version, changed, onOpen }: Props) {
  const [data, setData] = useState<{ groups: WhoGroup[]; names: string[] } | null>(null);
  const [failed, setFailed] = useState(false);
  const [gone, setGone] = useState<Set<number>>(new Set()); // faces dealt with here (before the groups come again)
  const [skipped, setSkipped] = useState<Set<number>>(new Set()); // the clearest face of each group skipped
  const [follow, setFollow] = useState<{ name: string; faces: Face[] } | null>(null);
  const [waitingFor, setWaitingFor] = useState<string | null>(null);
  const [ticked, setTicked] = useState<Set<number>>(new Set());
  const [order, setOrder] = useState<number[] | null>(null); // "Most like selected"
  const [typed, setTyped] = useState("");
  const scroller = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let live = true;
    void version;
    getWho()
      .then((d) => {
        if (!live) return;
        setData(d);
        setGone(new Set()); // (the groups as they are now: after an Undo, faces dealt with here are back)
      })
      .catch(() => live && setFailed(true));
    return () => {
      live = false;
    };
  }, [version]);

  const groups = useMemo(
    () =>
      (data?.groups ?? [])
        .map((g) => ({ ...g, faces: g.faces.filter((f) => !gone.has(f.id)) }))
        .filter((g) => g.faces.length >= 2),
    [data, gone],
  );
  // a group is skipped while its clearest face was in one skipped (so it stays skipped when worked out again)
  let waiting = groups.filter((g) => !skipped.has(g.faces[0]!.id));
  const allSkipped = !waiting.length && groups.length > 0;
  if (allSkipped) waiting = groups; // every group was skipped: round again
  const group = follow || waitingFor ? null : (waiting[0] ?? null);
  const shownBase = follow ? follow.faces : waitingFor ? [] : (group?.faces ?? []);
  const shown = order ? order.map((id) => shownBase.find((f) => f.id === id)).filter((f): f is Face => !!f) : shownBase;
  const key = shownBase.map((f) => f.id).join(",");

  // a new group: nothing ticked; one that looks like someone has their name filled in (only the ticked are named)
  // biome-ignore lint/correctness/useExhaustiveDependencies: on a new group only
  useEffect(() => {
    setTicked(new Set());
    setOrder(null);
    if (scroller.current) scroller.current.scrollTop = 0; // (from the top, wherever the last group was left)
    if (follow) setTyped(follow.name);
    else if (group?.tier === "known" && group.like) setTyped(group.like);
  }, [key]);

  const next = () => {
    setTyped("");
    setTicked(new Set());
    setOrder(null);
  };
  const drop = (ids: number[]) => setGone((g) => new Set([...g, ...ids]));

  const name = typed.trim();
  const tickedIds = shown.filter((f) => ticked.has(f.id)).map((f) => f.id);
  const sweep = useSweep(
    shown.map((f) => f.id),
    ticked,
    setTicked,
    scroller,
  );

  const nameTicked = (picked?: string) => {
    const name = (picked ?? typed).trim();
    if (!tickedIds.length || !name) return;
    drop(tickedIds);
    next();
    if (follow) {
      setFollow(null);
      void changed(nameFaces(tickedIds, name));
      return;
    }
    setWaitingFor(name);
    void changed(nameFaces(tickedIds, name))
      .then(() => getFollowUp(name))
      .then((r) => setFollow(r.faces.length ? { name, faces: r.faces } : null))
      .catch(() => setFollow(null))
      .finally(() => setWaitingFor(null));
  };
  const restArentThem = () => {
    if (!follow) return;
    const who = name || follow.name;
    const no = shown.filter((f) => !ticked.has(f.id)).map((f) => f.id);
    setFollow(null);
    next();
    void changed(confirmFaces(tickedIds, no, who));
  };
  const skip = () => {
    if (follow) setFollow(null);
    else if (group) {
      const ids = group.faces.map((f) => f.id);
      setSkipped((s) => new Set(allSkipped ? ids : [...s, ...ids]));
    }
    next();
  };
  const noOne = () => {
    const ids = tickedIds.length ? tickedIds : shown.map((f) => f.id);
    drop(ids);
    if (follow) setFollow(null);
    next();
    void changed(hideFaces(ids));
  };
  const mostLike = () => {
    likeTicked(
      shown.map((f) => f.id),
      tickedIds,
    )
      .then((r) => setOrder(r.faces))
      .catch(() => {});
  };

  if (failed) return <p className="hp-people-note">HomePix isn't answering. Try again in a moment.</p>;
  if (!data) return <p className="hp-people-note">Looking for faces to ask about…</p>;
  const n = tickedIds.length;
  const heading = follow
    ? `Is this ${follow.name}?`
    : waitingFor
      ? `Looking for ${waitingFor}…`
      : !group
        ? "No one to ask about"
        : group.tier === "maybe"
          ? `Might be ${group.like}`
          : group.tier === "known"
            ? `Looks like ${group.like}`
            : "Someone new?";
  const sub = follow
    ? `Select the ones that are ${follow.name}, then press Enter.`
    : group
      ? "Select the faces of one person"
      : null;
  // the name a group looks like, to tap: it names the ticked
  const offer = !follow && group && group.tier !== "new" ? group.like : null;
  return (
    <div className="hp-people">
      <div className="hp-people-head">
        <div className="hp-people-head-text">
          <h2 className="hp-people-title">{heading}</h2>
          {sub && <p className="hp-people-sub">{sub}</p>}
        </div>
        {shown.length > 0 && <Button onPress={skip}>Skip</Button>}
      </div>
      <div className="hp-people-scroll hp-sweep-area" ref={scroller} {...sweep.handlers}>
        {sweep.band}
        <FaceGrid
          faces={shown}
          ticked={ticked}
          onToggle={sweep.tap}
          onOpen={onOpen}
          empty={
            waitingFor
              ? `Looking for faces that might be ${waitingFor} too…`
              : "Everyone's been named, or there's no one to ask about yet."
          }
        />
      </div>
      {shown.length > 0 && (
        <div className="hp-dock">
          <div className="hp-dock-name">
            <NameField
              names={data.names}
              value={typed}
              onChange={setTyped}
              onEnter={() => nameTicked()}
              onPick={(picked) => nameTicked(picked)}
              inline
            />
            <Button variant="primary" isDisabled={!n || !name} onPress={() => nameTicked()}>
              {n ? `Name ${plural(n)}` : "Name them"}
            </Button>
          </div>
          <div className="hp-dock-row">
            {offer && <Button onPress={() => nameTicked(offer)}>{offer}</Button>}
            {follow && (
              <Button isDisabled={n >= shown.length || !name} onPress={restArentThem}>
                {`No pictures of ${follow.name} here`}
              </Button>
            )}
            <Button isDisabled={!n || n >= shown.length} onPress={mostLike}>
              Most like selected
            </Button>
            <Button onPress={noOne}>{NO_ONE}</Button>
          </div>
        </div>
      )}
    </div>
  );
}
