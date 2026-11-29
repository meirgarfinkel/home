// SPDX-License-Identifier: AGPL-3.0-or-later
// One photo in its own rectangle (the caller sizes it to the photo's shape): the preview underneath, the sharp
// image on top, each shown only once fully arrived and decoded, so it sharpens in place (nothing moves or fills
// in from the top). The preview stays under the sharp image once shown: no black frame between them. Until anything has arrived, a dark grey rectangle of its shape. `delay`: for a photo just opened, a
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
  const [sharpIn, setSharpIn] = useState(false); // arrived and decoded: ready to draw at once
  const [previewShown, setPreviewShown] = useState(false); // once shown, it stays (under the sharp image)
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
  useEffect(() => {
    if (waited && previewIn && !sharpIn) setPreviewShown(true);
  }, [waited, previewIn, sharpIn]);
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
          style={{ visibility: previewShown ? "visible" : "hidden" }}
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
          onLoad={(e) => {
            // a downloaded image still has to be decoded: shown before that, it draws nothing for a frame or two
            const img = e.currentTarget;
            (img.decode ? img.decode() : Promise.resolve()).catch(() => {}).then(() => setSharpIn(true));
          }}
          onError={onError}
        />
      )}
    </div>
  );
}
