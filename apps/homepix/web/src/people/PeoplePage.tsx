// SPDX-License-Identifier: AGPL-3.0-or-later
// The People page (the old homepix's): first "Who is this?" while there are faces to name, then everyone named,
// most photographed first, each with their face. A tap opens their photos.
import { useEffect, useState } from "react";
import { facePicture, getPeople, type PeopleList } from "../api.ts";
import { photos } from "../timeline/format.ts";

type Props = { version: number; go: (path: string) => void };

export function usePeople(version: number) {
  const [list, setList] = useState<PeopleList | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let live = true;
    void version; // (asked again after each change)
    getPeople()
      .then((l) => live && setList(l))
      .catch(() => live && setFailed(true));
    return () => {
      live = false;
    };
  }, [version]);
  return { list, failed };
}

export function FacePicture({ id, round = false }: { id: number | null; round?: boolean }) {
  const [broken, setBroken] = useState(false);
  const cls = round ? "hp-face hp-face--round" : "hp-face";
  if (id === null || broken) return <span className={`${cls} hp-face--none`} aria-hidden />;
  return <img className={cls} src={facePicture(id)} alt="" loading="lazy" onError={() => setBroken(true)} />;
}

function Tile({ href, go, children }: { href: string; go: (path: string) => void; children: React.ReactNode }) {
  return (
    <a
      className="hp-person"
      href={href}
      onClick={(e) => {
        e.preventDefault();
        go(href);
      }}
    >
      {children}
    </a>
  );
}

export function PeoplePage({ version, go }: Props) {
  const { list, failed } = usePeople(version);
  if (failed) return <p className="hp-people-note">HomePix isn't answering. Try again in a moment.</p>;
  if (!list) return <p className="hp-people-note">Looking for everyone…</p>;
  return (
    <div className="hp-people">
      <div className="hp-people-scroll">
        <div className="hp-people-grid">
          {list.who !== null && (
            <Tile href="/who" go={go}>
              <span className="hp-face hp-face--round hp-face--who" aria-hidden />
              <span className="hp-person-name">Who is this?</span>
              <span className="hp-person-count">{list.who ? `${list.who.toLocaleString()} to name` : "all named"}</span>
            </Tile>
          )}
          {list.people.map((p) => (
            <Tile key={p.id} href={`/person/${p.id}`} go={go}>
              <FacePicture id={p.face?.id ?? null} round />
              <span className="hp-person-name">{p.name}</span>
              <span className="hp-person-count">{photos(p.photos)}</span>
            </Tile>
          ))}
        </div>
        {list.people.length === 0 && <p className="hp-people-note">No one named yet.</p>}
      </div>
    </div>
  );
}
