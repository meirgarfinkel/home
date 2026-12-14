// SPDX-License-Identifier: AGPL-3.0-or-later
// Setting up a camera (the first run, and Settings → Change camera), carried over from the old app's wizard: a Kasa
// camera already working in the Kasa app; a new or reset Kasa camera, with a TP-Link account or without one; or
// another brand, found on the network or by its address.
import { Button, ProgressLine, TextField } from "@home/design";
import { useEffect, useState } from "react";
import {
  addKasa,
  addOther,
  answerNewKasa,
  type Camera,
  cancelNewKasa,
  type Found,
  getNewKasa,
  type Onboarding,
  scanOther,
  startNewKasa,
} from "./api.ts";

type Path = "choose" | "kasa" | "new-account" | "new-local" | "other";

const messageOf = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong.");

export function Setup({ onDone, first }: { onDone: (camera: Camera | null) => void; first: boolean }) {
  const [path, setPath] = useState<Path>("choose");
  const back = () => setPath("choose");
  return (
    <section className="hv-setup">
      {path === "choose" && (
        <>
          <h2>{first ? "Set up your camera" : "Set up a camera"}</h2>
          <p className="hv-muted">Which camera is it?</p>
          <div className="hv-choices">
            <Choice
              title="A Kasa camera that already works in the Kasa app"
              text="Type the email and password you use in the Kasa app. HomeView finds the camera on your Wi-Fi."
              onPick={() => setPath("kasa")}
            />
            <Choice
              title="A new or reset Kasa camera, with a TP-Link account"
              text="HomeView puts the camera on your Wi-Fi and links it to your TP-Link account, as the Kasa app would."
              onPick={() => setPath("new-account")}
            />
            <Choice
              title="A new or reset Kasa camera, without an account"
              text="The camera never links to an account or talks to TP-Link."
              onPick={() => setPath("new-local")}
            />
            <Choice
              title="Another brand (Reolink, Tapo, Amcrest, …)"
              text="Set it up in its own app first. HomeView finds it on your Wi-Fi, or you type its address."
              onPick={() => setPath("other")}
            />
          </div>
          {!first && <Button onPress={() => onDone(null)}>Cancel</Button>}
        </>
      )}
      {path === "kasa" && <KasaWorking onDone={onDone} onBack={back} />}
      {(path === "new-account" || path === "new-local") && (
        <NewKasa withAccount={path === "new-account"} onDone={onDone} onBack={back} />
      )}
      {path === "other" && <Other onDone={onDone} onBack={back} />}
    </section>
  );
}

function Choice({ title, text, onPick }: { title: string; text: string; onPick: () => void }) {
  return (
    <button type="button" className="hv-choice" onClick={onPick}>
      <strong>{title}</strong>
      <span className="hv-muted">{text}</span>
    </button>
  );
}

function Problem({ text }: { text: string | null }) {
  return text ? (
    <p className="hv-error" role="alert">
      {text}
    </p>
  ) : null;
}

function KasaWorking({ onDone, onBack }: { onDone: (c: Camera) => void; onBack: () => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function find() {
    setBusy(true);
    setError(null);
    try {
      onDone((await addKasa(email, password)).camera);
    } catch (e) {
      setError(messageOf(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form
      className="ds-card"
      onSubmit={(e) => {
        e.preventDefault();
        if (!busy) void find();
      }}
    >
      <h2>Your Kasa login</h2>
      <p className="hv-muted">The email and password you sign in to the Kasa app with. They stay on this computer.</p>
      <TextField label="Email" type="email" value={email} onChange={setEmail} autoComplete="username" />
      <TextField
        label="Password"
        type="password"
        value={password}
        onChange={setPassword}
        autoComplete="current-password"
      />
      {busy && <ProgressLine label="Looking for your camera…" />}
      <Problem text={error} />
      <div className="hv-actions">
        <Button onPress={onBack}>Back</Button>
        <Button variant="primary" type="submit" isDisabled={busy || !email || !password}>
          Find my camera
        </Button>
      </div>
    </form>
  );
}

const POLL_MS = 1000;

function NewKasa({
  withAccount,
  onDone,
  onBack,
}: {
  withAccount: boolean;
  onDone: (c: Camera | null) => void;
  onBack: () => void;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [job, setJob] = useState<Onboarding | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!job || job.phase === "done" || job.phase === "failed" || job.phase === "choose-wifi") return;
    const t = setInterval(() => {
      getNewKasa()
        .then(setJob)
        .catch(() => undefined);
    }, POLL_MS);
    return () => clearInterval(t);
  }, [job]);

  async function act(f: () => Promise<Onboarding>) {
    setError(null);
    try {
      setJob(await f());
    } catch (e) {
      setError(messageOf(e));
    }
  }

  async function cancel() {
    if (job && job.phase !== "done" && job.phase !== "failed") await cancelNewKasa().catch(() => undefined);
    setJob(null);
    onBack();
  }

  if (!job) {
    return (
      <form
        className="ds-card"
        onSubmit={(e) => {
          e.preventDefault();
          void act(() => startNewKasa(withAccount ? "account" : "local", email, password));
        }}
      >
        <h2>{withAccount ? "Your TP-Link account" : "Without an account"}</h2>
        {withAccount ? (
          <>
            <p className="hv-muted">
              The camera is linked to this account at the end, as the Kasa app does. Make one in the Kasa app first if
              you don't have one.
            </p>
            <TextField label="Email" type="email" value={email} onChange={setEmail} autoComplete="username" />
            <TextField
              label="Password"
              type="password"
              value={password}
              onChange={setPassword}
              autoComplete="current-password"
            />
          </>
        ) : (
          <p>
            The camera never links to an account or talks to TP-Link, and it keeps its built-in login (admin / admin).
            That means anyone on your Wi-Fi who knows that login can watch it directly. The Kasa app won't show it.
          </p>
        )}
        <Problem text={error} />
        <div className="hv-actions">
          <Button onPress={onBack}>Back</Button>
          <Button variant="primary" type="submit" isDisabled={withAccount && (!email || !password)}>
            Continue
          </Button>
        </div>
      </form>
    );
  }

  return (
    <div className="ds-card">
      <Step job={job} onAnswer={(a) => act(() => answerNewKasa(a))} onDone={onDone} />
      <Problem text={error} />
      {job.phase !== "done" && <Button onPress={cancel}>Cancel</Button>}
    </div>
  );
}

function Step({
  job,
  onAnswer,
  onDone,
}: {
  job: Onboarding;
  onAnswer: (a: Record<string, string>) => void;
  onDone: (c: Camera | null) => void;
}) {
  switch (job.phase) {
    case "reset-camera":
      return (
        <>
          <h2>1. Reset the camera</h2>
          <p>
            Plug the camera in near this computer. Hold its reset button for about 10 seconds, until it chimes or its
            light blinks amber and green. Then wait for the light to blink again.
          </p>
          <Button variant="primary" onPress={() => onAnswer({ type: "camera-reset" })}>
            The camera is reset
          </Button>
        </>
      );
    case "join-camera-wifi":
      return (
        <>
          <h2>2. The camera's own Wi-Fi</h2>
          {job.auto_wifi ? (
            <p>This computer is joining the camera's Wi-Fi{job.camera_wifi ? ` (${job.camera_wifi})` : ""}.</p>
          ) : (
            <p>
              On this computer, join the camera's own Wi-Fi, named like Kasa_Camera_…. HomeView finds the camera there.
            </p>
          )}
          <ProgressLine label={job.camera ? "Found the camera. Signing in…" : "Looking for the camera…"} />
        </>
      );
    case "scanning":
      return <ProgressLine label="The camera is looking for Wi-Fi networks…" />;
    case "choose-wifi":
      return <ChooseWifi job={job} onAnswer={onAnswer} />;
    case "sending":
      return <ProgressLine label="Sending your Wi-Fi to the camera…" />;
    case "return-home":
      return job.auto_wifi ? (
        <ProgressLine label="Rejoining your home Wi-Fi…" />
      ) : (
        <>
          <h2>4. Back to your Wi-Fi</h2>
          <p>Join this computer back to your home Wi-Fi. HomeView waits for the camera to show up there.</p>
          <ProgressLine label="Waiting for the camera…" />
        </>
      );
    case "waiting-for-camera":
      return <ProgressLine label="Waiting for the camera to join your Wi-Fi (up to 2 minutes)…" />;
    case "finishing":
      return <ProgressLine label="Finishing…" />;
    case "done":
      return (
        <>
          <h2>Ready: {job.result?.name}</h2>
          {job.result?.linked && <p>The camera is linked to your TP-Link account.</p>}
          {job.result?.warnings.map((w) => (
            <p key={w} className="hv-muted">
              {w}
            </p>
          ))}
          <Button variant="primary" onPress={() => onDone(null)}>
            Watch
          </Button>
        </>
      );
    case "failed":
      return (
        <>
          <p className="hv-error" role="alert">
            {job.error?.message}
          </p>
          <Button variant="primary" onPress={() => onAnswer({ type: "retry" })}>
            Try again
          </Button>
        </>
      );
  }
}

function ChooseWifi({ job, onAnswer }: { job: Onboarding; onAnswer: (a: Record<string, string>) => void }) {
  const networks = job.networks ?? [];
  const [ssid, setSsid] = useState(networks[0]?.ssid ?? "");
  const [passphrase, setPassphrase] = useState("");
  const [name, setName] = useState("");
  const chosen = networks.find((n) => n.ssid === ssid);
  return (
    <form
      className="hv-form"
      onSubmit={(e) => {
        e.preventDefault();
        onAnswer({ type: "wifi", ssid, passphrase, name });
      }}
    >
      <h2>3. Your home Wi-Fi</h2>
      <p className="hv-muted">The networks the camera can see. It needs a 2.4 GHz one.</p>
      <fieldset className="hv-networks">
        <legend className="hv-muted">Network</legend>
        {networks.map((n) => (
          <label key={n.ssid} className="hv-network">
            <input type="radio" name="ssid" value={n.ssid} checked={ssid === n.ssid} onChange={() => setSsid(n.ssid)} />
            <span>{n.ssid}</span>
            {n.open && <span className="hv-muted">open</span>}
          </label>
        ))}
      </fieldset>
      {!chosen?.open && (
        <TextField label="Wi-Fi password" type="password" value={passphrase} onChange={setPassphrase} />
      )}
      <TextField label="The camera's name" placeholder="Nursery" value={name} onChange={setName} />
      <Button variant="primary" type="submit" isDisabled={!ssid || (!chosen?.open && !passphrase)}>
        Send it to the camera
      </Button>
    </form>
  );
}

function Other({ onDone, onBack }: { onDone: (c: Camera) => void; onBack: () => void }) {
  const [found, setFound] = useState<Found[] | null>(null);
  const [picked, setPicked] = useState<Found | null>(null);
  const [typed, setTyped] = useState(false);
  const [host, setHost] = useState("");
  const [rtsp, setRtsp] = useState("");
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    scanOther()
      .then((r) => setFound(r.cameras))
      .catch(() => setFound([]));
  }, []);

  async function save() {
    setBusy(true);
    setError(null);
    try {
      const body = picked
        ? { host: picked.host, port: picked.port, username, password, name }
        : rtsp
          ? { rtsp_url: rtsp, username, password, name }
          : { host, port: 80, username, password, name };
      onDone((await addOther(body)).camera);
    } catch (e) {
      setError(messageOf(e));
    } finally {
      setBusy(false);
    }
  }

  const chosen = picked !== null || (typed && (host || rtsp));
  return (
    <form
      className="ds-card"
      onSubmit={(e) => {
        e.preventDefault();
        if (!busy) void save();
      }}
    >
      <h2>Another brand</h2>
      {!typed && found === null && <ProgressLine label="Looking for cameras on your Wi-Fi…" />}
      {!typed && found !== null && (
        <>
          {found.length === 0 && (
            <p className="hv-muted">
              No camera answered. Turn on ONVIF in the camera's own app (some call it "third-party" access), or type its
              address.
            </p>
          )}
          {found.map((f) => (
            <label key={f.host} className="hv-network">
              <input type="radio" name="cam" checked={picked?.host === f.host} onChange={() => setPicked(f)} />
              <span>{f.name}</span>
              <span className="hv-muted">{f.host}</span>
            </label>
          ))}
          <Button
            onPress={() => {
              setTyped(true);
              setPicked(null);
            }}
          >
            Type its address instead
          </Button>
        </>
      )}
      {typed && (
        <>
          <TextField label="The camera's address" placeholder="192.168.1.30" value={host} onChange={setHost} />
          <TextField
            label="Or its stream address"
            placeholder="rtsp://192.168.1.30:554/stream1"
            description="From the camera's own app or manual. Leave the login out of it."
            value={rtsp}
            onChange={setRtsp}
          />
        </>
      )}
      {chosen && (
        <>
          <TextField label="The camera's username" value={username} onChange={setUsername} autoComplete="off" />
          <TextField label="The camera's password" type="password" value={password} onChange={setPassword} />
          <TextField label="Its name" placeholder="Porch" value={name} onChange={setName} />
        </>
      )}
      {busy && <ProgressLine label="Checking the camera…" />}
      <Problem text={error} />
      <div className="hv-actions">
        <Button onPress={onBack}>Back</Button>
        <Button variant="primary" type="submit" isDisabled={!chosen || busy}>
          Use this camera
        </Button>
      </div>
    </form>
  );
}
