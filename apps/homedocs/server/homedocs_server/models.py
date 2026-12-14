# SPDX-License-Identifier: AGPL-3.0-or-later
"""The models: what each candidate is (models.json, pinned by revision and sha256), and loading one to use.

Five roles, each a small interface the rest of the app uses (tests swap in fakes with the same methods):

- dense (Embedder): .embed(texts) -> unit-length float32 rows; .embed_question(q) -> one row; .key, .dim
- sparse (SparseEncoder): .encode(texts) -> [{token id: weight}] for passages (the model runs, at indexing
  time); .query(q) -> {token id: weight} for a question (a tokenizer lookup weighted by the model's idf: no
  model run, so the question costs nothing); .key
- rerank (Reranker): .score(question, passages) -> [float], higher is better
- marker (Marker): .mark(question, passages) -> per passage [(start, end, score)], character spans in the
  passage marking the words that answer the question

- chat: a GGUF file, run by llama.cpp's llama-server (chat.py), not loaded here

Every other model runs under ONNX Runtime with its own tokenizer.json (Hugging Face's `tokenizers`).
"""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import numpy as np

Role = Literal["dense", "sparse", "rerank", "marker", "chat"]
SPEC_FILE = Path(__file__).with_name("models.json")


def models_dir() -> Path:
    """Where model files are kept: $HOMEDOCS_MODELS, or the development cache."""
    env = os.environ.get("HOMEDOCS_MODELS")
    return Path(env).expanduser() if env else Path.home() / ".cache" / "homedocs-dev" / "models"


def threads(share: float = 1.0) -> int:
    """How many threads a model may use: a share of the computer's cores, at least one."""
    return max(1, int((os.cpu_count() or 2) * share))


class ModelMissing(FileNotFoundError):
    """A model's files aren't in models_dir() (not downloaded, or not exported yet)."""


@dataclass(frozen=True)
class ModelSpec:
    key: str  # a variant: "arctic-xs-int8" and "arctic-xs" are two candidates
    role: Role
    repo: str  # the Hugging Face repository
    revision: str  # its commit, pinned
    files: dict[str, str]  # file in the repository -> sha256 (downloaded by tools/fetch_models.py)
    onnx: str  # the ONNX file in the model's folder (downloaded, or made by tools/export_onnx.py)
    licence: str
    query_prefix: str = ""  # put before a question (dense), as the model card says
    passage_prefix: str = ""  # put before a passage (dense), as the model card says
    pooling: Literal["cls", "mean", "last"] = "cls"
    max_tokens: int = 512
    export: str | None = None  # the transformers task export_onnx.py uses when the repo has no ONNX
    idf: str | None = None  # sparse: the file of each token's query weight
    notes: str = ""
    extra: dict = field(default_factory=dict)

    @property
    def folder(self) -> Path:
        return models_dir() / self.repo.replace("/", "--")

    def ready(self) -> bool:
        return all((self.folder / f).is_file() for f in self.files) and (self.folder / self.onnx).is_file()


def _read_specs() -> dict[str, ModelSpec]:
    data = json.loads(SPEC_FILE.read_text(encoding="utf-8"))
    return {d["key"]: ModelSpec(**d) for d in data["candidates"]}


CANDIDATES: dict[str, ModelSpec] = _read_specs()


def load(spec: ModelSpec, share: float = 1.0):
    """The model for spec, ready to use (share: of the cores it may use). Raises ModelMissing."""
    if not spec.ready():
        raise ModelMissing(f"{spec.key}: its files aren't in {spec.folder}")
    if spec.role == "chat":
        raise ValueError(f"{spec.key}: a chat model is run by llama-server (chat.LlamaServer)")
    cls = {"dense": Embedder, "sparse": SparseEncoder, "rerank": Reranker, "marker": Marker}[spec.role]
    return cls(spec, share)


class _Onnx:
    """An ONNX Runtime session and the model's tokenizer."""

    def __init__(self, spec: ModelSpec, share: float):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        ort.disable_telemetry_events()  # (as well as ORT_DISABLE_TELEMETRY, set in __init__.py)
        self.spec = spec
        self.key = spec.key
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = threads(share)
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        self.session = ort.InferenceSession(str(spec.folder / spec.onnx), opts, providers=["CPUExecutionProvider"])
        self.inputs = {i.name: i for i in self.session.get_inputs()}
        self.tok = Tokenizer.from_file(str(spec.folder / "tokenizer.json"))
        self.tok.no_padding()
        self.tok.no_truncation()

    def _batch(self, encodings) -> dict[str, np.ndarray]:
        """Model inputs for encodings, padded to the longest."""
        n = max(len(e.ids) for e in encodings)
        pad = self.tok.token_to_id("[PAD]") or self.tok.token_to_id("<pad>") or 0
        ids = np.full((len(encodings), n), pad, np.int64)
        mask = np.zeros((len(encodings), n), np.int64)
        types = np.zeros((len(encodings), n), np.int64)
        for i, e in enumerate(encodings):
            ids[i, : len(e.ids)] = e.ids
            mask[i, : len(e.ids)] = 1
            types[i, : len(e.ids)] = e.type_ids
        feed = {"input_ids": ids, "attention_mask": mask}
        if "token_type_ids" in self.inputs:
            feed["token_type_ids"] = types
        if "position_ids" in self.inputs:
            feed["position_ids"] = np.broadcast_to(np.arange(n, dtype=np.int64), ids.shape).copy()
        for name, inp in self.inputs.items():  # a decoder exported with its cache: an empty one
            if name.startswith("past_key_values"):
                shape = [len(encodings) if d == "batch_size" else 0 if isinstance(d, str) else d for d in inp.shape]
                feed[name] = np.zeros(shape, np.float32)
        return feed

    def _encode(self, texts: list[str]):
        self.tok.enable_truncation(self.spec.max_tokens)
        return self.tok.encode_batch(texts)

    def _encode_pairs(self, question: str, passages: list[str]):
        """The question with each passage; a question over half the model's tokens is cut to half first (else
        the passage has no room, and the tokenizer refuses)."""
        self.tok.no_truncation()
        half = self.spec.max_tokens // 2
        q = self.tok.encode(question, add_special_tokens=False)
        if len(q.ids) > half:
            question = question[: q.offsets[half - 1][1]]
        self.tok.enable_truncation(self.spec.max_tokens, strategy="only_second")
        return self.tok.encode_batch([(question, p) for p in passages])


class Embedder(_Onnx):
    def __init__(self, spec, share):
        super().__init__(spec, share)
        self.dim = int(self.session.get_outputs()[0].shape[-1])

    def embed(self, texts: list[str], batch: int = 8) -> np.ndarray:
        """Passages' vectors."""
        return self._vectors([self.spec.passage_prefix + t for t in texts], batch)

    def _vectors(self, texts: list[str], batch: int = 8) -> np.ndarray:
        out = []
        for at in range(0, len(texts), batch):
            enc = self._encode(texts[at : at + batch])
            feed = self._batch(enc)
            hidden = self.session.run(None, feed)[0]
            mask = feed["attention_mask"]
            if hidden.ndim == 2:  # the model pools itself
                vec = hidden
            elif self.spec.pooling == "cls":
                vec = hidden[:, 0]
            elif self.spec.pooling == "mean":
                vec = (hidden * mask[..., None]).sum(1) / mask.sum(1, keepdims=True)
            else:  # last real token
                vec = hidden[np.arange(len(enc)), mask.sum(1) - 1]
            out.append(vec.astype(np.float32))
        if not out:
            return np.zeros((0, self.dim), np.float32)
        vecs = np.concatenate(out)
        return vecs / np.maximum(np.linalg.norm(vecs, axis=1, keepdims=True), 1e-12)

    def embed_question(self, question: str) -> np.ndarray:
        return self._vectors([self.spec.query_prefix + question])[0]


class SparseEncoder(_Onnx):
    """The opensearch inference-free sparse models: a passage's weights are, for each vocabulary token, the
    most any of its tokens gives it (log(1 + log(1 + relu(logit))), their v3 activation); a question's are
    its own tokens, each weighted by the model's idf."""

    def __init__(self, spec, share):
        super().__init__(spec, share)
        idf = json.loads((spec.folder / spec.idf).read_text(encoding="utf-8"))
        self.idf = {self.tok.token_to_id(t): w for t, w in idf.items() if self.tok.token_to_id(t) is not None}
        self.special = {self.tok.token_to_id(t) for t in ("[CLS]", "[SEP]", "[PAD]", "[UNK]", "[MASK]")} - {None}

    def encode(self, texts: list[str], batch: int = 8, min_weight: float | None = None) -> list[dict[int, float]]:
        from .config import SPARSE_MIN_WEIGHT

        floor = SPARSE_MIN_WEIGHT if min_weight is None else min_weight
        out = []
        for at in range(0, len(texts), batch):
            feed = self._batch(self._encode(texts[at : at + batch]))
            logits = self.session.run(None, feed)[0]  # batch × tokens × vocabulary
            logits = np.where(feed["attention_mask"][..., None] == 1, logits, 0)
            values = np.log1p(np.log1p(np.maximum(logits.max(1), 0)))
            for row in values:
                ids = np.nonzero(row >= floor)[0]
                out.append({int(i): float(row[i]) for i in ids if int(i) not in self.special})
        return out

    def query(self, question: str) -> dict[int, float]:
        ids = self.tok.encode(question, add_special_tokens=False).ids
        return {i: self.idf[i] for i in set(ids) if self.idf.get(i, 0.0) > 0}


class Reranker(_Onnx):
    def score(self, question: str, passages: list[str], batch: int = 16) -> list[float]:
        out = []
        for at in range(0, len(passages), batch):
            feed = self._batch(self._encode_pairs(question, passages[at : at + batch]))
            logits = self.session.run(None, feed)[0]
            out.extend(float(x) for x in (logits[:, -1] if logits.ndim == 2 else logits))
        return out


class Marker(_Onnx):
    """A token classifier (verbatim-rag): per passage token, how likely it's part of the answer. Tokens at or
    above MARK_THRESHOLD are joined into character spans; spans closer than MARK_MERGE_GAP characters are
    joined (as the model's own code does)."""

    def mark(self, question: str, passages: list[str]) -> list[list[tuple[int, int, float]]]:
        from .config import MARK_MERGE_GAP, MARK_THRESHOLD

        if not passages:
            return []
        enc = self._encode_pairs(question, passages)
        feed = self._batch(enc)
        logits = self.session.run(None, feed)[0]  # batch × tokens × classes
        e = np.exp(logits - logits.max(-1, keepdims=True))
        positive = (e[..., 1:].sum(-1) / e.sum(-1)).astype(np.float32)
        out = []
        for i, en in enumerate(enc):
            raw, cur = [], None
            for sid, (s, t), p in zip(en.sequence_ids, en.offsets, positive[i], strict=False):
                if sid == 1 and s != t and p >= MARK_THRESHOLD:
                    cur = [s, t, float(p)] if cur is None else [cur[0], t, max(cur[2], float(p))]
                elif cur is not None:
                    raw.append(cur)
                    cur = None
            if cur is not None:
                raw.append(cur)
            merged: list[list] = []
            for s, t, p in raw:
                if merged and s - merged[-1][1] <= MARK_MERGE_GAP:
                    merged[-1][1] = max(merged[-1][1], t)
                    merged[-1][2] = max(merged[-1][2], p)
                else:
                    merged.append([s, t, p])
            out.append([(s, t, p) for s, t, p in merged])
        return out
