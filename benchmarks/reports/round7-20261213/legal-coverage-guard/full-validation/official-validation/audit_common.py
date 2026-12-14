"""Shared provenance checks for one fresh official LegalBench-RAG validation.

Importing this module performs no corpus loading, ingestion or retrieval.
Scientific references are read only by the separate audit/host entry points.
"""
from __future__ import annotations

import gzip
import hashlib
import importlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
PROVIDER_NAME = "ai-memory-book-sections-guarded"
PROVIDER_MODULE = "memory_bench.memory.ai_memory_book_sections_guarded"
ADAPTER_VERSION = "session-sections-guarded-v1"
UPSTREAM_COMMIT = "100c6c0725645b2a3199bf972fb0ad42ded1d0bd"
ARCHIVE_SHA = "27431be37db9b1db23f8ab790a42d076adb1f72d7f9e7562e36a10573405f88d"
ARCHIVE_BYTES = 90591976


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def read(path):
    path = Path(path)
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)


def read_rows(path):
    path = Path(path)
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    return [json.loads(line) for line in raw.splitlines() if line]


def child(root, relative):
    root = Path(root).resolve()
    result = (root / relative).resolve()
    require(result != root and root in result.parents, "Pinned path escapes root: " + relative)
    return result


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def load_plan(path, expected_sha=None):
    path = Path(path).resolve()
    plan = read(path)
    require(plan.get("draft", False) is False, "A preparation template is not an executable freeze")
    if expected_sha is not None:
        require(sha(path) == expected_sha, "Authorized plan SHA256 differs")
    require(plan["schema"] == "ai-memory-book-round7-legal-official-v1", "Wrong official-stage plan")
    require(plan["upstream_commit"] == UPSTREAM_COMMIT, "Upstream revision changed")
    require(plan["provider"] == {"module": PROVIDER_MODULE, "name": PROVIDER_NAME,
                                  "adapter_version": ADAPTER_VERSION}, "Undeclared provider")
    require(plan["protocol"] == {"dataset": "legalbench-rag", "split": "mini", "mode": "retrieval",
                                "documents": 714, "queries": 776, "k": 5, "joined_token_budget": 4096,
                                "filename_profile": "neutral"}, "Official protocol changed")
    require(plan["maximum_official_runs"] == 1, "Single fresh official execution required")
    for key in ("reference_rows", "baseline_rows", "guard_reference_rows", "reference_summary",
                "split_path", "document_receipts"):
        require(plan[key] in plan["evidence_hashes"], "Unpinned evidence path: " + key)
    archive = plan["data_archive"]
    require(archive["sha256"] == ARCHIVE_SHA and archive["bytes"] == ARCHIVE_BYTES,
            "Original public dataset archive identity changed")
    return plan


def verify_sources(plan, upstream, *, verify_git=True):
    """Hash actual project, patched upstream, distributed provider and core bytes."""
    upstream = Path(upstream).resolve()
    for field in ("source_hashes", "evidence_hashes"):
        require(plan[field], "Missing complete " + field)
        for relative, expected in plan[field].items():
            require(sha(child(ROOT, relative)) == expected, "Frozen project/evidence changed: " + relative)
    required_audits = {str((HERE / name).relative_to(ROOT)) for name in
                       ("audit_common.py", "audit_official.py", "audit_store.py", "host.py", "run_official.py",
                        "test_audit_contracts.py")}
    require(required_audits <= set(plan["source_hashes"]), "Official audit/host closure incomplete")
    base_modules = {
        "src/memory_bench/memory/ai_memory_book.py",
        "src/memory_bench/memory/ai_memory_book_sections.py",
        "src/memory_bench/memory/ai_memory_book_routed.py",
        "src/memory_bench/memory/ai_memory_book_passage.py",
        "src/memory_bench/dataset/knowledge.py", "src/memory_bench/dataset/knowledge_data.py",
        "src/memory_bench/dataset/base.py", "src/memory_bench/models.py",
        "src/memory_bench/modes/retrieval.py", "src/memory_bench/utils.py",
        "src/memory_bench/runner.py", "src/memory_bench/cli.py",
    }
    require(base_modules <= set(plan["upstream_source_hashes"]), "CLI/scorer/provider upstream closure incomplete")
    for field in ("upstream_source_hashes", "upstream_setup_modified_sha256"):
        for relative, expected in plan[field].items():
            require(sha(child(upstream, relative)) == expected, "Actual upstream bytes changed: " + relative)
    require(len(plan["provider_files"]) == 3, "Exactly v2/core/guard provider files required")
    provider_targets = set()
    for entry in plan["provider_files"]:
        source, target = child(ROOT, entry["source"]), child(upstream, entry["target"])
        require(plan["source_hashes"][entry["source"]] == entry["sha256"] == sha(source) == sha(target),
                "Distributed provider is not byte-identical: " + entry["target"])
        provider_targets.add(entry["target"])
    require(provider_targets == {
        "src/memory_bench/memory/ai_memory_book_sections_v2.py",
        "src/memory_bench/memory/ai_memory_book_sections_guard_core.py",
        "src/memory_bench/memory/ai_memory_book_sections_guarded.py"}, "Provider distribution layout changed")
    if verify_git:
        head = subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip()
        require(head == UPSTREAM_COMMIT, "Fresh upstream checkout revision changed")
        patch = subprocess.check_output(["git", "-C", str(upstream), "diff", "--binary", "HEAD"])
        require(hashlib.sha256(patch).hexdigest() == plan["optional_import_patch_sha256"],
                "Upstream tracked changes differ from the disclosed optional-import patch")
        unknown = subprocess.check_output(["git", "-C", str(upstream), "ls-files", "--others", "--exclude-standard"], text=True)
        # Actual result/cache outputs may be present after execution, but every untracked source must be declared.
        source_unknown = {line for line in unknown.splitlines() if line.startswith("src/")}
        require(source_unknown == provider_targets, "Undeclared upstream source injection")
    import memory_book
    from memory_book import _text_backend
    require(_text_backend.BACKEND_NAME == "native", "Actual MemoryBook native backend required")
    core = Path(memory_book.__file__).resolve().parent
    require({"store.py", "_native.c", "_text_backend.py"} <= set(plan["core_source_hashes"]),
            "Installed native core source closure incomplete")
    for relative, expected in plan["core_source_hashes"].items():
        require(sha(child(core, relative)) == expected, "Installed MemoryBook source changed: " + relative)
    provider = importlib.import_module(PROVIDER_MODULE)
    expected_provider = upstream / "src/memory_bench/memory/ai_memory_book_sections_guarded.py"
    require(Path(provider.__file__).resolve() == expected_provider.resolve(), "Loaded provider is not the actual AMB package copy")
    return {"project_sources": len(plan["source_hashes"]), "evidence_files": len(plan["evidence_hashes"]),
            "upstream_sources": len(plan["upstream_source_hashes"]),
            "patched_optional_modules": len(plan["upstream_setup_modified_sha256"]),
            "distributed_provider_files": 3, "installed_core_sources": len(plan["core_source_hashes"]),
            "native_backend": _text_backend.BACKEND_NAME}


def load_originals(plan):
    from memory_bench.dataset import get_dataset
    dataset = get_dataset("legalbench-rag")
    documents = dataset.load_documents("mini")
    queries = dataset.load_queries("mini")
    require(len(documents) == 714 and len(queries) == 776, "Incomplete official population")
    require(all(doc.filename == doc.id + ".txt" and doc.user_id is None for doc in documents),
            "Original neutral filenames/caller scopes changed")
    source_rows = [{"id": doc.id, "sha256": hashlib.sha256(doc.content.encode()).hexdigest(),
                    "characters": len(doc.content)} for doc in documents]
    require(digest(source_rows) == plan["corpus_content_receipt_sha256"], "Original full document content changed")
    query_digest = digest({"queries": [query.__dict__ for query in queries],
                           "gold_spans": dataset.suite("mini").spans})
    require(query_digest == plan["original_queries_and_gold_sha256"], "Original question/gold/order changed")
    receipts = read_rows(child(ROOT, plan["document_receipts"]))
    require(len(receipts) == 714, "Original full source receipt population changed")
    for doc, receipt in zip(documents, receipts, strict=True):
        require(receipt["document_id"] == doc.id and receipt["content_sha256"] == hashlib.sha256(doc.content.encode()).hexdigest(),
                "Original source content receipt differs: " + doc.id)
    return dataset, documents, queries


def project(user_id):
    # Independent copy of the published address convention; no source identifier is used in ranking.
    return "amb_" + hashlib.sha256(json.dumps(user_id, ensure_ascii=False).encode()).hexdigest()
