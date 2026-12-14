// SPDX-License-Identifier: AGPL-3.0-or-later
// Imports in Settings (PIX-9): one card per import, its folders, its line, and Edit (the computer only), Pause,
// Check now and Review (anywhere). New import automation and Edit need the computer's folder window, so on a phone they're
// replaced by words.
import { Button } from "@home/design";
import { useCallback, useEffect, useState } from "react";
import { checkImport, getImports, type ImportInfo, type Me, pauseImport } from "../api.ts";
import { ImportForm } from "./ImportForm.tsx";
import { importLine } from "./imports.ts";
import { Review } from "./Review.tsx";

type Props = { me: Me; onChanged: () => void };

export function Imports({ me, onChanged }: Props) {
  const onComputer = me.kind === "owner";
  const [list, setList] = useState<ImportInfo[] | null>(null);
  const [failed, setFailed] = useState(false);
  const reload = useCallback(() => {
    getImports()
      .then((l) => {
        setList(l);
        setFailed(false);
      })
      .catch(() => setFailed(true));
  }, []);
  useEffect(() => {
    reload();
    const timer = setInterval(reload, 15000);
    return () => clearInterval(timer);
  }, [reload]);
  const changed = () => {
    reload();
    onChanged();
  };

  const [form, setForm] = useState<{ editing: ImportInfo | null } | null>(null);
  const [reviewing, setReviewing] = useState<ImportInfo | null>(null);
  const [busy, setBusy] = useState<number | null>(null);
  const act = (id: number, work: Promise<unknown>) => {
    setBusy(id);
    work
      .catch(() => setFailed(true))
      .finally(() => {
        setBusy(null);
        changed();
      });
  };

  return (
    <>
      <h2>Imports</h2>
      {!onComputer && <p className="hp-muted">Set up imports on the computer</p>}
      {failed && <p>HomePix couldn't load the imports. Try again.</p>}
      {list?.map((imp) => (
        <div className="hp-folder ds-card" key={imp.id}>
          <div className="hp-folder-row">
            <span className="hp-folder-name">
              <strong>{imp.name}</strong>
              <span className="hp-muted">
                {imp.phone
                  ? `Photos sent from ${imp.name}`
                  : (imp.comesFrom ?? `${imp.comesFromLabel} (not connected)`)}{" "}
                → {imp.goesInto}
              </span>
              <span>{busy === imp.id ? "Checking…" : importLine(imp, new Date())}</span>
            </span>
            {imp.pending > 0 && !imp.paused && (
              <Button variant="primary" onPress={() => setReviewing(imp)}>
                Review
              </Button>
            )}
            {onComputer && <Button onPress={() => setForm({ editing: imp })}>Edit</Button>}
            <Button onPress={() => act(imp.id, pauseImport(imp.id, !imp.paused))}>
              {imp.paused ? "Resume" : "Pause"}
            </Button>
            {!imp.paused && <Button onPress={() => act(imp.id, checkImport(imp.id))}>Check now</Button>}
          </div>
        </div>
      ))}
      {onComputer && <Button onPress={() => setForm({ editing: null })}>New import automation</Button>}
      {form && <ImportForm editing={form.editing} onClose={() => setForm(null)} onSaved={changed} />}
      {reviewing && <Review imp={reviewing} onClose={() => setReviewing(null)} onDone={changed} />}
    </>
  );
}
