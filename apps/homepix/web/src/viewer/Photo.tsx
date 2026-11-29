// SPDX-License-Identifier: AGPL-3.0-or-later
// One photo in its own rectangle (the caller sizes it to the photo's shape): the preview underneath, the sharp
// image on top, each shown only once fully arrived, so it sharpens in place (nothing moves or fills in from the
// top). Until anything has arrived, a dark grey rectangle of its shape. `delay`: for a photo just opened, a
// sharp image that arrives within it shows directly (no preview flash on a fast connection).
import { useEffect, useLayoutEffect, useRef, useState } from "react";

type Props = {
  preview?: string;
  sharp?: string;
  priority: "high" | "low";
  delay: number;
  alt: string;
  onSharp?: () => void;
  onError?: () => void;
};

const arrived = (img: HTMLImageElement | null) => !!img?.complete && img.naturalWidth > 0;

export function Photo({ preview, sharp, priority, delay, alt, onSharp, onError }: Props) {
  const [waited, setWaited] = useState(delay <= 0);
  const [previewIn, setPreviewIn] = useState(false);
  const [sharpIn, setSharpIn] = useState(false);
  const previewImg = useRef<HTMLImageElement>(null);
  const sharpImg = useRef<HTMLImageElement>(null);
  useEffect(() => {
    if (delay <= 0) return;
    const timer = setTimeout(() => setWaited(true), delay);
    return () => clearTimeout(timer);
  }, [delay]);
  // already loaded (slid in, loaded ahead): shown before the first paint
  useLayoutEffect(() => {
    if (arrived(previewImg.current)) setPreviewIn(true);
    if (arrived(sharpImg.current)) setSharpIn(true);
  }, []);
  const said = useRef(onSharp);
  said.current = onSharp;
  useEffect(() => {
    if (sharpIn) said.current?.();
  }, [sharpIn]);
  const grey = waited && !previewIn && !sharpIn;
  return (
    <div className={grey ? "hp-photo is-grey" : "hp-photo"}>
      {preview && (
        <img
          ref={previewImg}
          src={preview}
          alt=""
          draggable={false}
          fetchPriority={priority}
          style={{ visibility: waited && previewIn && !sharpIn ? "visible" : "hidden" }}
          onLoad={() => setPreviewIn(true)}
        />
      )}
      {sharp && (
        <img
          ref={sharpImg}
          src={sharp}
          alt={alt}
          draggable={false}
          fetchPriority={priority}
          style={{ visibility: sharpIn ? "visible" : "hidden" }}
          onLoad={() => setSharpIn(true)}
          onError={onError}
        />
      )}
    </div>
  );
}
