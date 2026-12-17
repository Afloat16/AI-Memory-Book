"""Local CPU embedding for public records and queries. No repository model code."""

import hashlib
import re
from pathlib import Path

import numpy as np
import onnxruntime as ort
import tokenizers

DIGESTS = {
    "tokenizer.json": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
    "model.onnx": "6c9c6101a956d62dfb5e7190c538226c0c5bb9cb27b651234b6df063ee7dbfe4",
}


def encode(texts, model_dir):
    for name, digest in DIGESTS.items():
        if hashlib.sha256((model_dir / name).read_bytes()).hexdigest() != digest:
            raise ValueError("Unexpected local BGE asset")
    tok = tokenizers.Tokenizer.from_file(str(model_dir / "tokenizer.json"))
    tok.enable_truncation(max_length=116)
    tok.enable_padding()
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 4
    opts.inter_op_num_threads = 1
    opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
    model = ort.InferenceSession(str(model_dir / "model.onnx"), sess_options=opts,
                                 providers=["CPUExecutionProvider"])
    vecs = []
    for i in range(0, len(texts), 32):
        enc = tok.encode_batch(texts[i:i + 32])
        ids = np.array([e.ids for e in enc], dtype=np.int64)
        mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
        args = dict(input_ids=ids, attention_mask=mask, token_type_ids=np.zeros_like(ids))
        output = model.run(None, args)[0][:, 0, :].copy()
        vecs.append(output / np.linalg.norm(output, axis=-1, keepdims=True))
    return np.vstack(vecs)


def inputs(texts, queries):
    prefix = "Represent this sentence for searching relevant passages: "
    labels = re.compile(r"^(?:Type|Timestamp|Location|Short Caption|Caption|OCR|Summary|Detail|Tags): ", re.M)
    return [prefix + q for q in queries] + [labels.sub("", t) for t in texts]
