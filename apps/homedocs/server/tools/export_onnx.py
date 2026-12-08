# SPDX-License-Identifier: AGPL-3.0-or-later
"""Export a candidate whose repository has no ONNX file, from its downloaded files, into its folder's export/:
model.onnx (full precision) and model_int8.onnx (8-bit weights, onnxruntime's dynamic quantization).

Runs in a throwaway environment with torch (never one of homedocs' own dependencies):

    uv run --no-project --index https://download.pytorch.org/whl/cpu --index-strategy unsafe-best-match \\
        --with torch --with transformers --with onnx --with onnxruntime --with numpy \\
        apps/homedocs/server/tools/export_onnx.py KEY [KEY ...]
"""

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPECS = HERE.parent / "homedocs_server" / "models.json"


def models_dir() -> Path:
    env = os.environ.get("HOMEDOCS_MODELS")
    return Path(env).expanduser() if env else Path.home() / ".cache" / "homedocs-dev" / "models"


def export(entry: dict) -> None:
    import torch
    import transformers as tf
    from onnxruntime.quantization import QuantType, quantize_dynamic

    folder = models_dir() / entry["repo"].replace("/", "--")
    out = folder / "export"
    out.mkdir(exist_ok=True)
    cls = {
        "feature-extraction": tf.AutoModel,
        "fill-mask": tf.AutoModelForMaskedLM,
        "text-classification": tf.AutoModelForSequenceClassification,
        "token-classification": tf.AutoModelForTokenClassification,
    }[entry["export"]]
    config = tf.AutoConfig.from_pretrained(folder)
    config.architectures = None  # (a repository's own class, like verbatim's, isn't needed to run the weights)
    kwargs = {"attn_implementation": "eager"} if config.model_type == "modernbert" else {}
    model = cls.from_pretrained(folder, config=config, dtype=torch.float32, **kwargs).eval()
    tok = tf.AutoTokenizer.from_pretrained(folder)
    sample = tok(
        ["a question", "a passage with a few more words in it"], ["one", "two"], return_tensors="pt", padding=True
    )
    names = [n for n in ("input_ids", "attention_mask", "token_type_ids") if n in sample]
    output = {"feature-extraction": "last_hidden_state"}.get(entry["export"], "logits")
    axes = {n: {0: "batch", 1: "tokens"} for n in names} | {output: {0: "batch", 1: "tokens"}}

    class Wrapped(torch.nn.Module):
        def __init__(self, m):
            super().__init__()
            self.m = m

        def forward(self, *args):
            r = self.m(**dict(zip(names, args, strict=True)))
            return r.last_hidden_state if output == "last_hidden_state" else r.logits

    with torch.no_grad():
        torch.onnx.export(
            Wrapped(model),
            tuple(sample[n] for n in names),
            str(out / "model.onnx"),
            input_names=names,
            output_names=[output],
            dynamic_axes=axes,
            opset_version=17,
            dynamo=False,
        )
    quantize_dynamic(str(out / "model.onnx"), str(out / "model_int8.onnx"), weight_type=QuantType.QInt8)
    print(f"{entry['key']}: {out}")


def main(keys: list[str]) -> None:
    data = json.loads(SPECS.read_text(encoding="utf-8"))
    for entry in data["candidates"]:
        if entry["key"] in keys and entry.get("export"):
            export(entry)


if __name__ == "__main__":
    main(sys.argv[1:])
