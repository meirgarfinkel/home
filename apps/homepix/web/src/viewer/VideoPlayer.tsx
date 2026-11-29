// SPDX-License-Identifier: AGPL-3.0-or-later
// A video, played as it is (never converted: the owner's call). It starts when shown; the controls along the
// bottom are the design system's, so the look and the keys are ours: Space and Enter play and pause, J and L
// jump 10 s, M turns the sound off and on. The controls fade with the viewer's bar. A video the browser can't
// play says so; on the computer itself it can be opened in another app.
import { Button, Pebble, Slider } from "@home/design";
import { Pause, Play, Volume2, VolumeX } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { length } from "../timeline/format.ts";

const JUMP = 10;

type Props = {
  src: string;
  poster: string;
  owner: boolean;
  idle: boolean;
  offline?: boolean; // its drive is unplugged
  onOpenElsewhere: () => void;
};

export function VideoPlayer({ src, poster, owner, idle, offline, onOpenElsewhere }: Props) {
  const ref = useRef<HTMLVideoElement>(null);
  const [playing, setPlaying] = useState(false);
  const [muted, setMuted] = useState(false);
  const [time, setTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [failed, setFailed] = useState(false);

  const toggle = () => {
    const v = ref.current;
    if (!v) return;
    if (v.paused) v.play().catch(() => {});
    else v.pause();
  };
  const jump = (by: number) => {
    const v = ref.current;
    if (!v) return;
    v.currentTime = Math.min(v.duration || 0, Math.max(0, v.currentTime + by));
    setTime(v.currentTime);
  };
  const mute = () => {
    const v = ref.current;
    if (!v) return;
    v.muted = !v.muted;
    setMuted(v.muted);
  };

  useEffect(() => {
    ref.current?.play().catch(() => {});
  }, []);

  // Listened to once, for good: a listener swapped on every redraw misses the key that wakes the faded
  // controls (that key redraws the page while it's being handled, and the browser skips the swapped listener).
  const keys = useRef({ toggle, jump, mute });
  keys.current = { toggle, jump, mute };
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const k = e.key.toLowerCase();
      const { toggle, jump, mute } = keys.current;
      if (k === " " || k === "enter") {
        e.preventDefault();
        toggle();
      } else if (k === "j") jump(-JUMP);
      else if (k === "l") jump(JUMP);
      else if (k === "m") mute();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  return (
    <div className="hp-video">
      {/* biome-ignore lint/a11y/useMediaCaption: the owner's own videos have no caption tracks */}
      <video
        ref={ref}
        src={src}
        poster={poster}
        playsInline
        onClick={toggle}
        onPlay={() => setPlaying(true)}
        onPause={() => setPlaying(false)}
        onTimeUpdate={(e) => setTime(e.currentTarget.currentTime)}
        onLoadedMetadata={(e) => setDuration(e.currentTarget.duration)}
        onDurationChange={(e) => setDuration(e.currentTarget.duration)}
        onError={() => setFailed(true)}
      />
      {offline ? (
        <div className="hp-video__failed">
          <p>This video's drive is unplugged.</p>
        </div>
      ) : failed ? (
        <div className="hp-video__failed">
          <p>This video can't play in this browser.</p>
          {owner && (
            <Button variant="primary" onPress={onOpenElsewhere}>
              Open in another app
            </Button>
          )}
        </div>
      ) : (
        <div className={idle && playing ? "hp-video__controls is-hidden" : "hp-video__controls"}>
          <Pebble label={playing ? "Pause" : "Play"} icon={playing ? <Pause /> : <Play />} onPress={toggle} />
          <span className="hp-video__time">
            {length(time)} / {length(duration || ref.current?.duration || 0)}
          </span>
          <div className="hp-video__seek">
            <Slider
              label="Position"
              minValue={0}
              maxValue={Math.max(1, duration)}
              step={0.1}
              value={time}
              onChange={(t) => {
                if (ref.current) ref.current.currentTime = t;
                setTime(t);
              }}
            />
          </div>
          <Pebble label={muted ? "Sound on" : "Sound off"} icon={muted ? <VolumeX /> : <Volume2 />} onPress={mute} />
        </div>
      )}
    </div>
  );
}
