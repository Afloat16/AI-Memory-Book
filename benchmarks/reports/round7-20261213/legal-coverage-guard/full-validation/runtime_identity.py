"""Identify the actual native/tokenizer/scorer inputs without scoring data."""
from __future__ import annotations

import ast
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import sqlite3
import _sqlite3
import sys

import memory_book
from memory_book import _native, _text_backend, token_budget
from memory_book.token_budget import TokenCounter
import tiktoken
from tiktoken import _tiktoken
import tiktoken_ext.openai_public


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def snapshot(upstream):
    """Stable metadata only: no corpus loading, retrieval or scorer call."""
    memory_root = Path(memory_book.__file__).resolve().parent
    token_root = Path(tiktoken.__file__).resolve().parent
    modules = (_native, _text_backend, token_budget, _tiktoken, _sqlite3, tiktoken_ext.openai_public)
    paths = [Path(module.__file__).resolve() for module in modules if getattr(module, "__file__", None)]
    # This interpreter builds SQLite in; identify its interpreter binary
    # instead of inventing a nonexistent extension-file path.
    paths.append(Path(sys.executable).resolve())
    paths += [memory_root / "_native.c", *sorted(memory_root.glob("_native*.h"))]
    paths += [token_root / name for name in ("__init__.py", "core.py", "registry.py", "load.py", "model.py")]
    scorer = Path(upstream) / "src/memory_bench/dataset/knowledge.py"
    scorer_source = scorer.read_text()
    tree = ast.parse(scorer_source)
    dataset_class = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "LegalBenchRagDataset")
    method = next(node for node in dataset_class.body if isinstance(node, ast.FunctionDef) and node.name == "score_retrieval")
    method_source = ast.get_source_segment(scorer_source, method)
    encoding = TokenCounter("cl100k_base").encoding
    digest = hashlib.sha256()
    for token, rank in sorted(encoding._mergeable_ranks.items()):
        digest.update(len(token).to_bytes(4, "big"))
        digest.update(token)
        digest.update(rank.to_bytes(4, "big"))
    return {
        "python": sys.version, "python_executable": str(Path(sys.executable).resolve()),
        "platform": platform.platform(), "sqlite_version": sqlite3.sqlite_version,
        "sqlite_module_origin": _sqlite3.__spec__.origin,
        "memory_book_backend": _text_backend.BACKEND_NAME,
        "requested_backend": _text_backend.REQUESTED_BACKEND,
        "tiktoken_version": importlib.metadata.version("tiktoken"),
        "runtime_files": {str(path): {"sha256": sha(path), "bytes": path.stat().st_size} for path in sorted(set(paths))},
        "encoding": {"name": encoding.name, "mergeable_token_count": len(encoding._mergeable_ranks),
                     "mergeable_ranks_sha256": digest.hexdigest(),
                     "mergeable_ranks_hash_format": "Sort by token bytes; append big-endian uint32 byte-length, token bytes, big-endian uint32 rank",
                     "pattern_sha256": hashlib.sha256(encoding._pat_str.encode()).hexdigest(),
                     "special_tokens": dict(sorted(encoding._special_tokens.items()))},
        "official_scorer": {"path": str(scorer.resolve()), "file_sha256": sha(scorer),
                            "class": "LegalBenchRagDataset", "method": "score_retrieval",
                            "method_ast_source_sha256": hashlib.sha256(method_source.encode()).hexdigest()},
        "scope": "Native backend imported/identified, but this stage is source-ranker replay; no persisted-store ingestion or official CLI execution is claimed.",
    }


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(snapshot(args.upstream), indent=2))
