// SPDX-License-Identifier: AGPL-3.0-or-later
// The live stream into a <video>: go2rtc's fragmented MP4 through Media Source Extensions (ManagedMediaSource on
// an iPhone, iOS 17.1+), kept near the live edge. Ported from the old homeview's MSE player.

type MediaSourceCtor = typeof MediaSource;

/** The codecs go2rtc can send, in its own order; the page offers the ones this browser plays. */
const CODECS = [
  "avc1.640029",
  "avc1.64002A",
  "avc1.640033",
  "hvc1.1.6.L153.B0",
  "mp4a.40.2",
  "mp4a.40.5",
  "flac",
  "opus",
];

export function mediaSource(): MediaSourceCtor | undefined {
  const w = window as unknown as { ManagedMediaSource?: MediaSourceCtor; MediaSource?: MediaSourceCtor };
  return w.MediaSource ?? w.ManagedMediaSource;
}

/** The codecs to ask go2rtc for (comma-separated), or "" when this browser has no MSE. */
export function playableCodecs(ctor = mediaSource()): string {
  if (!ctor) return "";
  return CODECS.filter((c) => ctor.isTypeSupported(`video/mp4; codecs="${c}"`)).join(",");
}

const CATCH_UP_LAG = 0.6; // seconds behind the live edge before speeding up
const JUMP_LAG = 2.5; // ... before jumping
const TARGET_LAG = 0.25;
const KEEP_BACK = 10; // seconds of history kept in the buffer

export class Player {
  private ms: MediaSource | undefined;
  private sb: SourceBuffer | undefined;
  private url: string | undefined;
  private queue: ArrayBuffer[] = [];
  private lastTrim = 0;

  constructor(private readonly video: HTMLVideoElement) {}

  /** A new stream of this MIME type (from go2rtc's "mse" answer). */
  reset(mimeType: string): void {
    this.destroy();
    const Ctor = mediaSource();
    if (!Ctor) throw new Error("This browser can't play live video.");
    if (!Ctor.isTypeSupported(mimeType)) {
      throw new Error(
        /hvc1|hev1/.test(mimeType)
          ? "This browser can't play this camera's video (H.265). Try another browser, or set the camera to H.264."
          : "This browser can't play this camera's video.",
      );
    }
    const ms = new Ctor();
    this.ms = ms;
    this.video.disableRemotePlayback = true; // (ManagedMediaSource needs it unless AirPlay is offered)
    this.url = URL.createObjectURL(ms);
    this.video.src = this.url;
    ms.addEventListener(
      "sourceopen",
      () => {
        if (this.ms !== ms) return;
        try {
          ms.duration = Number.POSITIVE_INFINITY; // (live: no end, nothing to seek to)
        } catch {
          // (a browser that won't: it still plays)
        }
        const sb = ms.addSourceBuffer(mimeType);
        sb.mode = "segments";
        sb.addEventListener("updateend", () => this.updated());
        this.sb = sb;
        this.pump();
      },
      { once: true },
    );
  }

  append(data: ArrayBuffer): void {
    this.queue.push(data);
    if (this.queue.length > 300) this.queue.splice(1, this.queue.length - 150); // (a hidden tab: no backlog)
    this.pump();
  }

  destroy(): void {
    this.queue = [];
    this.sb = undefined;
    if (this.ms?.readyState === "open") {
      try {
        this.ms.endOfStream();
      } catch {
        // already ended
      }
    }
    this.ms = undefined;
    if (this.url) {
      this.video.removeAttribute("src");
      this.video.load();
      URL.revokeObjectURL(this.url);
      this.url = undefined;
    }
  }

  private pump(): void {
    const sb = this.sb;
    if (!sb || sb.updating || this.queue.length === 0) return;
    const next = this.queue.shift() as ArrayBuffer;
    try {
      sb.appendBuffer(next);
    } catch (e) {
      if (e instanceof DOMException && e.name === "QuotaExceededError") {
        this.queue.unshift(next);
        this.trim(true);
      }
    }
  }

  private updated(): void {
    this.followLiveEdge();
    if (!this.trim(false)) this.pump();
  }

  private trim(force: boolean): boolean {
    const sb = this.sb;
    if (!sb || sb.updating || sb.buffered.length === 0) return false;
    const now = performance.now();
    if (!force && now - this.lastTrim < 5000) return false;
    const start = sb.buffered.start(0);
    const cutoff = this.video.currentTime - KEEP_BACK;
    if (cutoff <= start + 1) return false;
    this.lastTrim = now;
    sb.remove(start, cutoff);
    return true;
  }

  private followLiveEdge(): void {
    const v = this.video;
    const r = v.buffered;
    if (r.length === 0) return;
    const end = r.end(r.length - 1);
    const lastStart = r.start(r.length - 1);
    const lag = end - v.currentTime;
    if (v.currentTime < lastStart || lag > JUMP_LAG) v.currentTime = Math.max(lastStart, end - TARGET_LAG);
    else if (lag > CATCH_UP_LAG) v.playbackRate = 1.1;
    else if (lag < TARGET_LAG + 0.1) v.playbackRate = 1;
    if (v.paused) void v.play().catch(() => undefined);
  }
}
