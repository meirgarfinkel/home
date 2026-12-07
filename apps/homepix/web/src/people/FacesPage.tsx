// SPDX-License-Identifier: AGPL-3.0-or-later
// Someone's faces (the old homepix's), the least like them first: where the wrong ones are. Tick those that aren't
// them: "Not Ann", "Someone else…", "No one I know".
import { Button, Dialog } from "@home/design";
import { useEffect, useState } from "react";
import { type Face, getPersonFaces, hideFaces, likeTicked, nameFaces, notThem } from "../api.ts";
import { useSweep } from "../useSweep.tsx";
import { FaceGrid } from "./FaceGrid.tsx";
import { NameField } from "./NameField.tsx";
import { usePeople } from "./PeoplePage.tsx";

type Props = {
  id: number;
  version: number;
  changed: (done: Promise<unknown>) => Promise<void>;
  onOpen: (face: Face) => void;
  onName: (name: string) => void;
};

export function FacesPage({ id, version, changed, onOpen, onName }: Props) {
  const [data, setData] = useState<{ name: string; faces: Face[] } | null>(null);
  const [failed, setFailed] = useState(false);
  const [ticked, setTicked] = useState<Set<number>>(new Set());
  const [order, setOrder] = useState<number[] | null>(null);
  const [asking, setAsking] = useState(false);
  const [typed, setTyped] = useState("");
  const { list } = usePeople(version);
  const sweep = useSweep(order ?? data?.faces.map((f) => f.id) ?? [], ticked, setTicked);

  useEffect(() => {
    let live = true;
    void version;
    getPersonFaces(id)
      .then((d) => {
        if (!live) return;
        setData(d);
        onName(d.name);
        const there = new Set(d.faces.map((f) => f.id)); // (what's still theirs stays ticked)
        setTicked((t) => new Set([...t].filter((f) => there.has(f))));
      })
      .catch(() => live && setFailed(true));
    return () => {
      live = false;
    };
  }, [id, version, onName]);

  if (failed) return <p className="hp-people-note">HomePix isn't answering. Try again in a moment.</p>;
  if (!data) return <p className="hp-people-note">Looking for their faces…</p>;
  const faces = order ? order.map((f) => data.faces.find((x) => x.id === f)).filter((f): f is Face => !!f) : data.faces;
  const ids = faces.filter((f) => ticked.has(f.id)).map((f) => f.id);
  const n = ids.length;
  const after = (done: Promise<unknown>) => {
    setTicked(new Set());
    void changed(done);
  };
  const someoneElse = () => {
    const name = typed.trim();
    setAsking(false);
    if (name && name !== data.name) after(nameFaces(ids, name));
  };
  return (
    <div className="hp-people">
      <div className="hp-people-head">
        <p className="hp-people-sub">{`${data.faces.length.toLocaleString()} face${data.faces.length === 1 ? "" : "s"}. Select the faces that aren't them.`}</p>
      </div>
      <div className="hp-people-scroll hp-sweep-area" ref={sweep.area} {...sweep.handlers}>
        {sweep.band}
        <FaceGrid faces={faces} ticked={ticked} onToggle={sweep.tap} onOpen={onOpen} empty="No faces." />
      </div>
      {n > 0 && (
        <div className="hp-dock hp-dock-row">
          <Button onPress={() => after(notThem(ids, id))}>{`Not ${data.name}`}</Button>
          <Button
            onPress={() => {
              setTyped("");
              setAsking(true);
            }}
          >
            Someone else…
          </Button>
          <Button onPress={() => after(hideFaces(ids))}>No one I know</Button>
          <Button
            isDisabled={n >= faces.length}
            onPress={() =>
              likeTicked(
                faces.map((f) => f.id),
                ids,
              )
                .then((r) => setOrder(r.faces))
                .catch(() => {})
            }
          >
            Most like selected
          </Button>
        </div>
      )}
      <Dialog
        title="Who is this?"
        isOpen={asking}
        onOpenChange={setAsking}
        actions={
          <>
            <Button onPress={() => setAsking(false)}>Cancel</Button>
            <Button variant="primary" onPress={someoneElse}>
              Name
            </Button>
          </>
        }
      >
        <NameField
          names={(list?.people ?? []).map((p) => p.name).filter((p) => p !== data.name)}
          value={typed}
          onChange={setTyped}
          onEnter={someoneElse}
          autoFocus
        />
      </Dialog>
    </div>
  );
}
