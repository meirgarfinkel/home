// SPDX-License-Identifier: AGPL-3.0-or-later
// Someone's photos (the timeline's grid, newest first), with what can be done about them: their faces (where
// wrong matches are fixed), Rename, Same person as (merge), Forget. Every change is in Undo.
import { Button, Dialog } from "@home/design";
import { useState } from "react";
import { forgetPerson, type Me, mergePerson, type PersonPhotos, renamePerson } from "../api.ts";
import type { useGroups } from "../search/useGroups.ts";
import { monthName, photos } from "../timeline/format.ts";
import { TimelineView } from "../timeline/Timeline.tsx";
import { NameField } from "./NameField.tsx";
import { usePeople } from "./PeoplePage.tsx";

type Props = {
  me: Me;
  id: number;
  cols: number;
  found: ReturnType<typeof useGroups<PersonPhotos>>;
  version: number;
  go: (path: string) => void;
  changed: (done: Promise<unknown>) => Promise<void>;
  onOpen: (p: { id: number; month: string }) => void;
  covered: boolean;
  reveal: { id: number; month: string } | null;
};

export function PersonPage({ me, id, cols, found, version, go, changed, onOpen, covered, reveal }: Props) {
  const { list } = usePeople(version);
  const [asking, setAsking] = useState<"rename" | "merge" | "forget" | null>(null);
  const [typed, setTyped] = useState("");
  const name = list?.people.find((p) => p.id === id)?.name ?? found.result?.name ?? "";
  const others = (list?.people ?? []).filter((p) => p.id !== id).sort((a, b) => a.name.localeCompare(b.name));
  const close = () => setAsking(null);
  const rename = () => {
    const to = typed.trim();
    if (!to || to === name) return close();
    close();
    const done = renamePerson(id, to);
    void changed(done);
    // (someone else's name merges the two: on to them)
    done.then((r) => r.person !== id && go(`/person/${r.person}`)).catch(() => {});
  };
  const r = found.result;
  return (
    <div className="hp-search-page">
      <div className="hp-person-actions">
        <Button onPress={() => go(`/person/${id}/faces`)}>{`${name}'s faces`}</Button>
        <Button
          onPress={() => {
            setTyped(name);
            setAsking("rename");
          }}
        >
          Rename…
        </Button>
        {others.length > 0 && <Button onPress={() => setAsking("merge")}>Same person as…</Button>}
        <Button onPress={() => setAsking("forget")}>{`Forget ${name}…`}</Button>
      </div>
      {found.failed && <p className="hp-search-note">HomePix isn't answering. Try again in a moment.</p>}
      {r && <p className="hp-search-line">{photos(r.total)}</p>}
      {r && r.total > 0 && (
        <TimelineView
          me={me}
          cols={cols}
          timeline={found}
          onOpen={onOpen}
          covered={covered}
          reveal={reveal}
          heading={(key) => monthName(key)}
        />
      )}
      <Dialog
        title="Rename"
        isOpen={asking === "rename"}
        onOpenChange={(open) => !open && close()}
        actions={
          <>
            <Button onPress={close}>Cancel</Button>
            <Button variant="primary" onPress={rename}>
              Rename
            </Button>
          </>
        }
      >
        <p>{`A new name for ${name}:`}</p>
        <NameField names={others.map((p) => p.name)} value={typed} onChange={setTyped} onEnter={rename} autoFocus />
      </Dialog>
      <Dialog
        title="Same person"
        isOpen={asking === "merge"}
        onOpenChange={(open) => !open && close()}
        actions={<Button onPress={close}>Cancel</Button>}
      >
        <p>{`${name} is the same person as:`}</p>
        <div className="hp-name-matches">
          {others.map((p) => (
            <Button
              key={p.id}
              onPress={() => {
                close();
                void changed(mergePerson(id, p.id)).then(() => go(`/person/${p.id}`));
              }}
            >
              {p.name}
            </Button>
          ))}
        </div>
      </Dialog>
      <Dialog
        title={`Forget ${name}?`}
        isOpen={asking === "forget"}
        onOpenChange={(open) => !open && close()}
        actions={
          <>
            <Button onPress={close}>Cancel</Button>
            <Button
              variant="primary"
              onPress={() => {
                close();
                void changed(forgetPerson(id));
                go("/people");
              }}
            >
              Forget
            </Button>
          </>
        }
      >
        <p>Their faces become unnamed. Undo brings them back.</p>
      </Dialog>
    </div>
  );
}
