// SPDX-License-Identifier: AGPL-3.0-or-later
// The viewer: the camera's live picture and sound, like a video. It tries to start with sound (the phone app allows
// it); a browser that won't plays it muted, with the sound button (an icon: crossed out while off). Full fills the screen. The
// joystick and the arrow keys move a camera that pans and tilts. A dropped camera is said in words and comes back
// by itself.
import { buzz } from "@home/design";
import { Maximize, Minimize, Volume2, VolumeX } from "lucide-react";
import { type PointerEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { type Camera, move, stop } from "./api.ts";
import { ARROW_KEYS, Holder } from "./hold.ts";
import { Joystick } from "./Joystick.tsx";
import { type LiveState, watch } from "./live.ts";

/** The phone app's bridge (window.HomeViewApp), when the page is inside it. */
type AppBridge = { fullscreen?: (on: boolean) => void };
const appBridge = () => (window as unknown as { HomeViewApp?: AppBridge }).HomeViewApp;

const CONTROLS_FOR_MS = 3500;

/** A phone or tablet (no hover): the controls show on a tap there. */
function useTouch(): boolean {
  const query = "(hover: none)";
  const [touch, setTouch] = useState(() => typeof matchMedia === "function" && matchMedia(query).matches);
  useEffect(() => {
    if (typeof matchMedia !== "function") return;
    const m = matchMedia(query);
    const onChange = () => setTouch(m.matches);
    m.addEventListener("change", onChange);
    return () => m.removeEventListener("change", onChange);
  }, []);
  return touch;
}

const SAY: Record<LiveState, string> = {
  connecting: "Connecting to the camera…",
  playing: "",
  away: "The camera isn't answering. Trying again…",
  unplayable: "This browser can't play the camera's video.",
};

export function Viewer({ camera }: { camera: Camera }) {
  const box = useRef<HTMLDivElement>(null);
  const video = useRef<HTMLVideoElement>(null);
  const [live, setLive] = useState<LiveState>("connecting");
  const [message, setMessage] = useState<string | null>(null);
  const [sound, setSound] = useState(false);
  const [full, setFull] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const triedSound = useRef(false);
  const appFull = useRef(false);
  const touch = useTouch();
  const [shown, setShown] = useState(false); // (on a phone: the controls over the picture, after a tap)
  const hideTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);

  useEffect(() => {
    const v = video.current;
    if (!v) return;
    triedSound.current = false;
    return watch({
      video: v,
      cameraId: camera.id,
      onState: (s, m) => {
        setLive(s);
        setMessage(m ?? null);
      },
    });
  }, [camera.id]);

  // Once the picture plays, try sound: allowed in the phone app, refused by a browser until a tap.
  useEffect(() => {
    const v = video.current;
    if (live !== "playing" || !v || triedSound.current) return;
    triedSound.current = true;
    v.muted = false;
    v.play()
      .then(() => setSound(true))
      .catch(() => {
        v.muted = true;
        setSound(false);
        void v.play().catch(() => undefined);
      });
  }, [live]);

  function toggleSound() {
    const v = video.current;
    if (!v) return;
    buzz();
    const on = v.muted;
    v.muted = !on;
    setSound(on);
    if (on) void v.play().catch(() => undefined);
  }

  const toggleFull = useCallback(() => {
    buzz();
    const app = appBridge();
    if (app?.fullscreen) {
      const next = !appFull.current;
      appFull.current = next;
      app.fullscreen(next);
      setFull(next);
      return;
    }
    if (document.fullscreenElement) void document.exitFullscreen().catch(() => undefined);
    else void box.current?.requestFullscreen?.().catch(() => undefined);
  }, []);

  useEffect(
    () => () => {
      if (appFull.current) appBridge()?.fullscreen?.(false); // (leaving the viewer gives the phone its bars back)
    },
    [],
  );

  useEffect(() => {
    const onChange = () => setFull(document.fullscreenElement !== null);
    document.addEventListener("fullscreenchange", onChange);
    return () => document.removeEventListener("fullscreenchange", onChange);
  }, []);

  const holder = useMemo(
    () =>
      new Holder({
        move: (d) => move(camera.id, d),
        stop: () => stop(camera.id),
        onProblem: setProblem,
      }),
    [camera.id],
  );
  useEffect(() => () => holder.release(), [holder]);

  // The arrow keys do what the joystick does.
  useEffect(() => {
    if (!camera.ptz) return;
    const down = (e: KeyboardEvent) => {
      const d = ARROW_KEYS[e.key];
      if (!d || e.target instanceof HTMLInputElement) return;
      e.preventDefault();
      holder.push(d);
    };
    const up = (e: KeyboardEvent) => {
      if (ARROW_KEYS[e.key] === holder.holding) holder.release();
    };
    const blur = () => holder.release();
    window.addEventListener("keydown", down);
    window.addEventListener("keyup", up);
    window.addEventListener("blur", blur);
    return () => {
      window.removeEventListener("keydown", down);
      window.removeEventListener("keyup", up);
      window.removeEventListener("blur", blur);
    };
  }, [camera.ptz, holder]);

  useEffect(() => {
    if (!problem) return;
    const t = setTimeout(() => setProblem(null), 4000);
    return () => clearTimeout(t);
  }, [problem]);

  const said = live === "playing" ? null : (message ?? SAY[live]);
  // On a phone the controls show on a tap on the picture and hide by themselves after a few seconds (not while
  // the joystick is held); a tap on the picture while they show hides them. Elsewhere they always show.
  const reveal = useCallback(() => {
    setShown(true);
    clearTimeout(hideTimer.current);
    const later = () => {
      hideTimer.current = setTimeout(() => (holder.holding ? later() : setShown(false)), CONTROLS_FOR_MS);
    };
    later();
  }, [holder]);
  useEffect(() => () => clearTimeout(hideTimer.current), []);

  function tapped(e: PointerEvent<HTMLDivElement>) {
    if (!touch) return;
    const onControl = (e.target as Element).closest(".hv-controls > *, .hv-full, .hv-stick");
    if (onControl || !shown) reveal();
    else {
      clearTimeout(hideTimer.current);
      setShown(false);
    }
  }

  return (
    <div
      ref={box}
      className="hv-viewer"
      data-full={full || undefined}
      data-controls={touch && !shown ? "hidden" : undefined}
      onPointerDown={tapped}
    >
      <video ref={video} className="hv-video" autoPlay muted playsInline aria-label={`${camera.name}, live`} />
      {said && (
        <p className="hv-said" role="status">
          {said}
        </p>
      )}
      {problem && (
        <p className="hv-problem" role="alert">
          {problem}
        </p>
      )}
      <button
        type="button"
        className="hv-chip hv-full"
        onClick={toggleFull}
        aria-label={full ? "Exit full screen" : "Full screen"}
      >
        {full ? <Minimize aria-hidden="true" /> : <Maximize aria-hidden="true" />}
      </button>
      <div className="hv-controls">
        <button
          type="button"
          className="hv-chip"
          onClick={toggleSound}
          aria-label="Sound"
          aria-pressed={sound}
          data-on={sound || undefined}
        >
          {sound ? <Volume2 aria-hidden="true" /> : <VolumeX aria-hidden="true" />}
        </button>
      </div>
      {camera.ptz && (
        <div className="hv-stick">
          <Joystick onPush={(d) => holder.push(d)} onRelease={() => holder.release()} />
        </div>
      )}
    </div>
  );
}
