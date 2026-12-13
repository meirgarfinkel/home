// SPDX-License-Identifier: AGPL-3.0-or-later
// The live connection to one camera: the WebSocket to homeview (which passes it on to go2rtc), the player fed from
// it, and coming back by itself when the camera or the network drops. `onState` tells the page what to say.
import { Player, playableCodecs } from "./player.ts";

export type LiveState = "connecting" | "playing" | "away" | "unplayable";

const RETRY_MS = 3000;
const SILENT_MS = 8000; // nothing from the camera this long: it's away

export type LiveOptions = {
  video: HTMLVideoElement;
  cameraId: string;
  onState: (state: LiveState, message?: string) => void;
  /** The WebSocket's address (tests give their own). */
  url?: string;
  socket?: (url: string) => WebSocket;
};

export function liveUrl(cameraId: string, loc: Location = window.location): string {
  const scheme = loc.protocol === "https:" ? "wss:" : "ws:";
  return `${scheme}//${loc.host}/api/cameras/${encodeURIComponent(cameraId)}/live`;
}

/** Starts watching; the returned function stops. */
export function watch(opts: LiveOptions): () => void {
  const player = new Player(opts.video);
  const codecs = playableCodecs();
  let ws: WebSocket | undefined;
  let retry: ReturnType<typeof setTimeout> | undefined;
  let silence: ReturnType<typeof setTimeout> | undefined;
  let stopped = false;

  if (!codecs) {
    opts.onState("unplayable", "This browser can't play live video.");
    return () => undefined;
  }

  const quiet = () => {
    clearTimeout(silence);
    silence = setTimeout(() => {
      opts.onState("away");
      ws?.close();
    }, SILENT_MS);
  };

  const again = () => {
    if (stopped) return;
    clearTimeout(retry);
    retry = setTimeout(connect, RETRY_MS);
  };

  function connect() {
    if (stopped) return;
    const url = opts.url ?? liveUrl(opts.cameraId);
    const socket = opts.socket ? opts.socket(url) : new WebSocket(url);
    ws = socket;
    socket.binaryType = "arraybuffer";
    socket.onopen = () => {
      socket.send(JSON.stringify({ type: "mse", value: codecs }));
      quiet();
    };
    socket.onmessage = (ev: MessageEvent) => {
      if (socket !== ws) return;
      quiet();
      if (typeof ev.data !== "string") {
        player.append(ev.data as ArrayBuffer);
        opts.onState("playing");
        return;
      }
      const msg = JSON.parse(ev.data) as { type: string; value?: string };
      if (msg.type === "mse" && msg.value) {
        try {
          player.reset(msg.value);
        } catch (e) {
          stopped = true;
          opts.onState("unplayable", e instanceof Error ? e.message : undefined);
          socket.close();
        }
      } else if (msg.type === "error") {
        opts.onState("away");
        socket.close(); // (and again in a moment)
      }
    };
    socket.onclose = () => {
      if (socket !== ws) return;
      clearTimeout(silence);
      if (!stopped) opts.onState("away");
      again();
    };
  }

  opts.onState("connecting");
  connect();
  return () => {
    stopped = true;
    clearTimeout(retry);
    clearTimeout(silence);
    ws?.close();
    player.destroy();
  };
}
