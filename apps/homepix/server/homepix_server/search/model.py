# SPDX-License-Identifier: AGPL-3.0-or-later
# Adapted from homepix (GPL-3.0, same author).
"""The search model (MobileCLIP S0): photos and phrases become comparable readings, 512 numbers each.

The files are downloaded once, pinned to one revision with their checksums, into the data folder's `models/`
(the folder the old homepix used, so they're usually there already); everything after that is offline."""

import hashlib
import os
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

from .tokens import ClipTokenizer

SIZE = 256  # what the model looks at: a 256 px square (the thumbnails' small size)

GH = "https://media.githubusercontent.com/media/opencv/opencv_zoo/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/"
HF = "https://huggingface.co/Xenova/mobileclip_s0/resolve/757d59c9c6870a76a4b0306f05f5061bca15c39f/"
MODELS = {
    # local name: (url, size in bytes, sha256)
    "clip_vision.onnx": (
        HF + "onnx/vision_model.onnx",
        45_543_630,
        "17d3c037b1d488c10c50e09f6009ea5a198caef4e0e8f4ea5617b7cb2d067ac0",
    ),
    "clip_text.onnx": (
        HF + "onnx/text_model_int8.onnx",
        42_799_230,
        "fc8d87978623385c17a46331ffb9cb5ab7fe8b61c513c094602b85f08edd0a0b",
    ),
    "clip_tokenizer.json": (
        HF + "tokenizer.json",
        2_224_081,
        "72ed5c96db5729294468543e4bc75fce14ca63f58e37300290189ba1c1e52b85",
    ),
    # finding and telling faces apart (people/finder.py): OpenCV's YuNet and SFace, pinned as the old homepix
    "face_detect.onnx": (
        GH + "face_detection_yunet/face_detection_yunet_2023mar.onnx",
        232_589,
        "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    ),
    "face_embed.onnx": (
        GH + "face_recognition_sface/face_recognition_sface_2021dec.onnx",
        38_696_353,
        "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
    ),
}


class ModelMissing(RuntimeError):
    """A model file isn't here and couldn't be downloaded; the message says why, plainly."""


def ensure_models(folder: Path, names: list[str]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        url, size, sha = MODELS[name]
        dest = folder / name
        if dest.exists() and dest.stat().st_size == size:
            continue
        part = dest.with_name(name + ".part")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "homepix"})
            with urllib.request.urlopen(req, timeout=60, context=None) as r, open(part, "wb") as out:
                while chunk := r.read(1 << 20):
                    out.write(chunk)
            if part.stat().st_size != size or hashlib.sha256(part.read_bytes()).hexdigest() != sha:
                raise ModelMissing(f"the download of {name} didn't match its checksum")
            part.replace(dest)
        except OSError as e:
            raise ModelMissing(f"couldn't download {name} ({e})") from e
        finally:
            part.unlink(missing_ok=True)


def _unit(v: np.ndarray) -> np.ndarray:
    v = np.asarray(v, dtype=np.float32)
    return v / max(float(np.linalg.norm(v)), 1e-12)


def _session(path: Path):
    import onnxruntime as ort

    ort.disable_telemetry_events()
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = max(1, (os.cpu_count() or 2) // 2)  # leave half the computer free
    opts.inter_op_num_threads = 1
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    opts.log_severity_level = 3
    return ort.InferenceSession(str(path), sess_options=opts, providers=["CPUExecutionProvider"])


def _output(session, wanted: str) -> str:
    names = [o.name for o in session.get_outputs()]
    return next((n for n in names if wanted in n), names[0])


class ImageModel:
    """A photo's reading."""

    def __init__(self, folder: Path):
        ensure_models(folder, ["clip_vision.onnx"])
        self.sess = _session(folder / "clip_vision.onnx")
        self.inp = self.sess.get_inputs()[0].name
        self.out = _output(self.sess, "image_embeds")

    def embed(self, img: Image.Image) -> np.ndarray:
        img = img.convert("RGB")
        w, h = img.size
        if (w, h) != (SIZE, SIZE):  # the middle square, as the thumbnails are
            side = min(w, h)
            left, top = (w - side) // 2, (h - side) // 2
            img = img.crop((left, top, left + side, top + side)).resize((SIZE, SIZE), Image.BILINEAR)
        x = np.asarray(img, dtype=np.float32) / 255.0  # MobileCLIP: no mean/std normalisation
        x = x.transpose(2, 0, 1)[None]
        return _unit(self.sess.run([self.out], {self.inp: x})[0][0])


class TextModel:
    """A phrase's reading, comparable with a photo's."""

    def __init__(self, folder: Path):
        ensure_models(folder, ["clip_text.onnx", "clip_tokenizer.json"])
        self.tok = ClipTokenizer(folder / "clip_tokenizer.json")
        self.sess = _session(folder / "clip_text.onnx")
        self.inputs = self.sess.get_inputs()
        self.out = _output(self.sess, "text_embeds")

    def embed(self, text: str) -> np.ndarray:
        ids = self.tok.encode(text)
        if len(ids) > 77:
            ids = ids[:76] + [ids[-1]]  # keep the end-of-text token
        mask = [1] * len(ids) + [0] * (77 - len(ids))
        ids = ids + [0] * (77 - len(ids))
        feed = {}
        for i in self.inputs:
            dtype = np.int32 if "int32" in i.type else np.int64
            feed[i.name] = np.array([mask if "mask" in i.name else ids], dtype=dtype)
        return _unit(self.sess.run([self.out], feed)[0][0])

    def phrase(self, text: str) -> np.ndarray:
        """The plain phrase blended with "a photo of ...": CLIP models search better that way."""
        return _unit(self.embed(text) + self.embed(f"a photo of {text}"))
