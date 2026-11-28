// SPDX-License-Identifier: AGPL-3.0-or-later
// HomePix's page: the timeline (phase 3), and on the computer itself, Use on your phone.
import { Bar, Button } from "@home/design";
import { useEffect, useState } from "react";
import { getMe, type Me } from "./api.ts";
import { Phone } from "./Phone.tsx";
import { AddFolder } from "./timeline/AddFolder.tsx";
import { SizeButtons } from "./timeline/SizeButtons.tsx";
import { StatusMenu } from "./timeline/StatusMenu.tsx";
import { TimelineView } from "./timeline/Timeline.tsx";
import { useCols } from "./timeline/useCols.ts";
import { useTimeline } from "./timeline/useTimeline.ts";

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

export function App() {
  const [me, setMe] = useState<Me | null>(null);
  const [failed, setFailed] = useState(false);
  const [path, go] = usePath();
  const [cols, setCols] = useCols(window.innerWidth);
  const timeline = useTimeline();

  useEffect(() => {
    getMe()
      .then(setMe)
      .catch(() => setFailed(true));
  }, []);

  const onPhone = me?.kind === "owner" && path === "/phone";
  return (
    <div className="hp-page">
      <Bar label="HomePix">
        <span className="hp-name">HomePix</span>
        <span className="hp-bar-end">
          {me && !onPhone && <SizeButtons cols={cols} onChange={setCols} />}
          {me?.kind === "owner" && !onPhone && <AddFolder onAdded={timeline.refresh} />}
          {me?.kind === "owner" &&
            (onPhone ? (
              <Button onPress={() => go("/")}>Back</Button>
            ) : (
              <Button onPress={() => go("/phone")}>Use on your phone</Button>
            ))}
          {me && timeline.data && <StatusMenu status={timeline.data.status} />}
        </span>
      </Bar>
      {failed && <p>HomePix isn't answering. Check that it's running on its computer, then reload this page.</p>}
      {me && (onPhone ? <Phone /> : <TimelineView me={me} cols={cols} timeline={timeline} />)}
    </div>
  );
}
