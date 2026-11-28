// SPDX-License-Identifier: AGPL-3.0-or-later
// homepix's page: the timeline (phase 3), and on the computer itself, Use on your phone.
import { Bar, Button } from "@home/design";
import { useEffect, useState } from "react";
import { getMe, type Me } from "./api.ts";
import { Phone } from "./Phone.tsx";
import { AddFolder } from "./timeline/AddFolder.tsx";
import { SizeButtons } from "./timeline/SizeButtons.tsx";
import { TimelineView } from "./timeline/Timeline.tsx";
import { useCols } from "./timeline/useCols.ts";

function usePath(): [string, (path: string) => void] {
  const [path, setPath] = useState(window.location.pathname);
  useEffect(() => {
    const onPop = () => setPath(window.location.pathname);
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);
  const go = (next: string) => {
    window.history.pushState(null, "", next);
    setPath(next);
  };
  return [path, go];
}

/** Who is using homepix, as a few words in the bar: nothing on the computer itself. */
function signedIn(me: Me): string | null {
  if (me.kind === "owner") return null;
  const who = me.name ?? me.login ?? "Someone";
  return me.device ? `${who} · ${me.device}` : who;
}

export function App() {
  const [me, setMe] = useState<Me | null>(null);
  const [failed, setFailed] = useState(false);
  const [path, go] = usePath();
  const [cols, setCols] = useCols(window.innerWidth);
  const [added, setAdded] = useState(0); // bumped when a folder is added, so the timeline looks again

  useEffect(() => {
    getMe()
      .then(setMe)
      .catch(() => setFailed(true));
  }, []);

  const onPhone = me?.kind === "owner" && path === "/phone";
  const who = me && signedIn(me);
  return (
    <div className="hp-page">
      <Bar label="homepix">
        <span className="hp-name">homepix</span>
        {who && <span className="hp-muted hp-who">{who}</span>}
        <span className="hp-bar-end">
          {me && !onPhone && <SizeButtons cols={cols} onChange={setCols} />}
          {me?.kind === "owner" && !onPhone && <AddFolder onAdded={() => setAdded((n) => n + 1)} />}
          {me?.kind === "owner" &&
            (onPhone ? (
              <Button onPress={() => go("/")}>Back</Button>
            ) : (
              <Button onPress={() => go("/phone")}>Use on your phone</Button>
            ))}
        </span>
      </Bar>
      {failed && <p>homepix isn't answering. Check that it's running on its computer, then reload this page.</p>}
      {me && (onPhone ? <Phone /> : <TimelineView me={me} cols={cols} added={added} />)}
    </div>
  );
}
