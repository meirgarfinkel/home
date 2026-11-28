// SPDX-License-Identifier: AGPL-3.0-or-later
// homepix's page in phase 2: who is here and, on the computer itself, Use on your phone.
import { Bar, Button } from "@home/design";
import { useEffect, useState } from "react";
import { getMe, type Me } from "./api.ts";
import { Phone } from "./Phone.tsx";
import { Who } from "./Who.tsx";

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
  const [path, go] = usePath();

  useEffect(() => {
    getMe()
      .then(setMe)
      .catch(() => {});
  }, []);

  const onPhone = me?.kind === "owner" && path === "/phone";
  return (
    <div className="hp-page">
      <Bar label="homepix">
        <span className="hp-name">homepix</span>
        {me?.kind === "owner" &&
          (onPhone ? (
            <Button onPress={() => go("/")}>Back</Button>
          ) : (
            <Button onPress={() => go("/phone")}>Use on your phone</Button>
          ))}
      </Bar>
      <main>{me && (onPhone ? <Phone /> : <Who me={me} />)}</main>
    </div>
  );
}
