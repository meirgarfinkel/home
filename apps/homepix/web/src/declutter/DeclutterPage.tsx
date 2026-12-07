// SPDX-License-Identifier: AGPL-3.0-or-later
// Declutter (the declutter design): photos that may be junk, by kind, most likely first. They're selected as on
// "Who is this?" (a tap, nothing selected to start with; a double click or a long press opens one). While some
// are selected, the head shows Keep (they aren't listed again) and Move to Trash; Undo in ☰ takes either back.
import { Button } from "@home/design";
import { useCallback, useEffect, useRef, useState } from "react";
import { type Declutter, getDeclutter, keepClutter, type Picked, type TimelineData, trashClutter } from "../api.ts";
import { plural } from "../duplicates/DuplicatesPage.tsx";
import { TickGrid } from "../TickGrid.tsx";
import { useSweep } from "../useSweep.tsx";
import "./declutter.css";

const HINT = "Select photos, then keep them or move them to the Trash.";

type Props = {
  version: number;
  thumbs: TimelineData["thumbs"];
  changed: (done: Promise<unknown>) => Promise<void>;
  onOpen: (id: number, key: string) => void;
};

export function DeclutterPage({ version, thumbs, changed, onOpen }: Props) {
  const [data, setData] = useState<Declutter | null>(null);
  const [failed, setFailed] = useState(false);
  const [ticked, setTicked] = useState<Set<number>>(new Set());
  const [unplugged, setUnplugged] = useState(0);
  const asked = useRef(0);
  const order = data ? data.sections.flatMap((s) => s.ids) : [];
  const sweep = useSweep(order, ticked, setTicked);
  const reload = useCallback(() => {
    const n = ++asked.current;
    getDeclutter()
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
  if (!data) return <p className="hp-people-note">Looking for clutter…</p>;

  // the selected, in the page's order (and only those still listed)
  const picked = data.sections.flatMap((s) =>
    s.ids.flatMap((id, i) => (ticked.has(id) ? [[id, s.fingerprints[i]!] as const] : [])),
  );
  const n = picked.length;
  const act = (send: (p: Picked) => Promise<{ ok: boolean; unplugged?: number }>) => {
    const ids = picked.map(([id]) => id);
    const fingerprints = picked.map(([, fp]) => fp);
    const gone = new Set(ids);
    setTicked(new Set());
    setUnplugged(0);
    // (they leave the list at once; the page asks again once the change is done)
    setData((d) => d && { ...d, sections: d.sections.map((s) => ({ ...s, ids: s.ids.filter((i) => !gone.has(i)) })) });
    void changed(send({ ids, fingerprints }).then((r) => setUnplugged(r.unplugged ?? 0)));
  };
  // (a tile is about 120 px wide: the larger thumbnail on a sharper screen)
  const size = 120 * (window.devicePixelRatio || 1) > thumbs.sizes[0]! ? thumbs.sizes.at(-1)! : thumbs.sizes[0]!;
  const shown = data.sections.filter((s) => s.ids.length);
  return (
    <div className="hp-people">
      <div className="hp-people-head">
        <div className="hp-people-head-text">
          <p className="hp-people-sub">{plural(data.total, "photo")}</p>
          {data.unread > 0 && (
            <p className="hp-people-sub">{`Still reading ${plural(data.unread, "photo")} for search.`}</p>
          )}
          {unplugged > 0 && (
            <p className="hp-people-sub" role="status">
              {`${plural(unplugged, "photo")} ${unplugged === 1 ? "is" : "are"} on a drive that isn't plugged in.`}
            </p>
          )}
          {data.problem && <p className="hp-people-sub">{data.problem}</p>}
        </div>
      </div>
      {shown.length > 0 && (
        <div className="hp-clutter-act">
          {n > 0 ? (
            <span className="hp-clutter-buttons">
              <Button onPress={() => act(keepClutter)}>{`Keep ${n}`}</Button>
              <Button variant="primary" onPress={() => act(trashClutter)}>
                {`Move ${n} to Trash`}
              </Button>
            </span>
          ) : (
            <p className="hp-people-sub">{HINT}</p>
          )}
        </div>
      )}
      <div className="hp-people-scroll hp-sweep-area" ref={sweep.area} {...sweep.handlers}>
        {sweep.band}
        {!data.problem && shown.length === 0 && <p className="hp-people-note">Nothing here looks like clutter.</p>}
        {shown.map((s) => {
          const fp = new Map(s.ids.map((id, i) => [id, s.fingerprints[i]!]));
          return (
            <section key={s.key} className="hp-clutter-section" aria-label={s.title}>
              <h2 className="hp-clutter-title">{`${s.title} · ${s.ids.length}`}</h2>
              <TickGrid
                items={s.ids.map((id) => ({ id }))}
                ticked={ticked}
                onToggle={sweep.tap}
                onOpen={(item) => onOpen(item.id, s.key)}
                label={(_, i) => `${s.title}, photo ${i + 1}`}
                picture={(item) => (
                  <img
                    className="hp-clutter-thumb"
                    src={`/thumbs/${fp.get(item.id)}-${size}.${thumbs.format}`}
                    alt=""
                    loading="lazy"
                    draggable={false}
                  />
                )}
              />
            </section>
          );
        })}
      </div>
    </div>
  );
}
