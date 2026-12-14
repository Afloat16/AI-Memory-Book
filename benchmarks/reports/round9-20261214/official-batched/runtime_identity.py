"""Identify real official-stage native/tokenizer/scorer inputs without scoring."""
from __future__ import annotations

import ast
import hashlib
import importlib.metadata
import os
from pathlib import Path
import platform
import sqlite3
import _sqlite3
import subprocess
import sys

from audit_common import ROOT, require, sha


def snapshot(upstream, plan):
    import memory_book
    from memory_book import _native, _text_backend, token_budget
    from memory_book.token_budget import TokenCounter
    import tiktoken
    from tiktoken import _tiktoken
    import tiktoken_ext.openai_public

    memory_root = Path(memory_book.__file__).resolve().parent
    token_root = Path(tiktoken.__file__).resolve().parent
    modules = (memory_book, _native, _text_backend, token_budget, tiktoken, _tiktoken,
               _sqlite3, tiktoken_ext.openai_public)
    paths = [Path(module.__file__).resolve() for module in modules if getattr(module, "__file__", None)]
    paths.append(Path(sys.executable).resolve())
    paths += [memory_root / "_native.c", *sorted(memory_root.glob("_native*.h"))]
    paths += [token_root / name for name in ("__init__.py", "core.py", "registry.py", "load.py", "model.py")]
    scorer = Path(upstream) / "src/memory_bench/dataset/knowledge.py"
    source = scorer.read_text()
    tree = ast.parse(source)
    dataset = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "LegalBenchRagDataset")
    method = next(node for node in dataset.body if isinstance(node, ast.FunctionDef) and node.name == "score_retrieval")
    encoding = TokenCounter("cl100k_base").encoding
    ranks = hashlib.sha256()
    for token, rank in sorted(encoding._mergeable_ranks.items()):
        ranks.update(len(token).to_bytes(4, "big"))
        ranks.update(token)
        ranks.update(rank.to_bytes(4, "big"))
    actual_encoding = {"name": encoding.name, "mergeable_token_count": len(encoding._mergeable_ranks),
                       "mergeable_ranks_sha256": ranks.hexdigest(),
                       "mergeable_ranks_hash_format": "Sort by token bytes; append big-endian uint32 byte-length, token bytes, big-endian uint32 rank",
                       "pattern_sha256": hashlib.sha256(encoding._pat_str.encode()).hexdigest(),
                       "special_tokens": dict(sorted(encoding._special_tokens.items()))}
    policy = plan["runtime_policy"]
    require(list(sys.version_info[:3]) == policy["python_version"] == [3, 12, 16], "Python patch version changed")
    require(_text_backend.BACKEND_NAME == policy["backend"] == "native", "Native backend required")
    require(importlib.metadata.version("tiktoken") == policy["tiktoken_version"] == "0.12.0", "Tokenizer version changed")
    require(actual_encoding == policy["encoding"], "Actual encoding tables/pattern/special tokens changed")
    require(memory_root == ROOT / "src/memory_book", "Current project native package is required")
    build = {name: os.getenv(name) for name in ("CC", "LDSHARED", "MEMORY_BOOK_BUILD_NATIVE")}
    require(build == policy["native_build"] == {"CC": "gcc", "LDSHARED": "gcc -shared", "MEMORY_BOOK_BUILD_NATIVE": "1"},
            "Frozen native build environment changed")
    installed = {}
    for name, version in plan["required_package_versions"].items():
        installed[name] = importlib.metadata.version(name)
        require(installed[name] == version, "Pinned installed dependency differs: " + name)
    token_file = Path(os.environ["TIKTOKEN_CACHE_DIR"]) / hashlib.sha1(plan["tokenizer_archive"]["url"].encode()).hexdigest()
    require(token_file.stat().st_size == plan["tokenizer_archive"]["bytes"] and
            sha(token_file) == plan["tokenizer_archive"]["sha256"], "Pinned tokenizer cache bytes changed")
    cpu = {}
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.is_file():
        cpu = {key.strip(): value.strip() for line in cpuinfo.read_text().split("\n\n", 1)[0].splitlines()
               if ":" in line for key, value in [line.split(":", 1)]
               if key.strip() in {"vendor_id", "model name", "cpu family", "model", "stepping", "microcode"}}
    return {
        "python": sys.version, "python_executable": str(Path(sys.executable).resolve()),
        "python_compiler": platform.python_compiler(), "platform": platform.platform(), "machine": platform.machine(),
        "sqlite_version": sqlite3.sqlite_version, "sqlite_module_origin": _sqlite3.__spec__.origin,
        "memory_book_backend": _text_backend.BACKEND_NAME, "requested_backend": _text_backend.REQUESTED_BACKEND,
        "memory_book_module": str(Path(memory_book.__file__).resolve()),
        "native_extension": str(Path(_native.__file__).resolve()), "native_build_environment": build,
        "native_compiler_version": subprocess.check_output(["gcc", "--version"], text=True), "cpu": cpu,
        "required_package_versions": installed, "tiktoken_version": importlib.metadata.version("tiktoken"),
        "runtime_files": {str(path): {"sha256": sha(path), "bytes": path.stat().st_size} for path in sorted(set(paths))},
        "encoding": actual_encoding, "tokenizer_cache_sha256": sha(token_file),
        "official_scorer": {"path": str(scorer.resolve()), "file_sha256": sha(scorer),
                            "class": "LegalBenchRagDataset", "method": "score_retrieval",
                            "method_ast_source_sha256": hashlib.sha256(ast.get_source_segment(source, method).encode()).hexdigest()},
        "scope": "Actual official-stage runtime identity. Fresh native content and actual returned responses require separate audits; no timing speedup is inferred.",
    }
