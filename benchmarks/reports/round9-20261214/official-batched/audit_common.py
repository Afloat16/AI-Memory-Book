"""Round9 provenance checks shared by unchanged response and store auditors.

Importing this module never loads benchmark data or starts evaluation. The
official CLI wrapper does not import this module or any scientific reference.
"""
from __future__ import annotations

import gzip
import hashlib
import importlib
import importlib.machinery
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PROVIDER_NAME = "ai-memory-book-sections-batched"
PROVIDER_MODULE = "memory_bench.memory.ai_memory_book_sections_batched"
ADAPTER_VERSION = "session-sections-guarded-shared-batched-v1"
IMPLEMENTATION = "shared-ranking-batched-anchors-v1"
UPSTREAM_COMMIT = "595afd0c78c6721339880a2145b8087db6081310"
ARCHIVE_SHA = "27431be37db9b1db23f8ab790a42d076adb1f72d7f9e7562e36a10573405f88d"
ARCHIVE_BYTES = 90591976
COPIES = {
    "benchmarks/amb_sections_optimized_core.py": "src/memory_bench/memory/ai_memory_book_sections_optimized_core.py",
    "benchmarks/amb_sections_batched_core.py": "src/memory_bench/memory/ai_memory_book_sections_batched_core.py",
    "benchmarks/amb_sections_batched_provider.py": "src/memory_bench/memory/ai_memory_book_sections_batched.py",
}
AUDITOR_ORIGINALS = {
    "audit_official.py": "764db7c1efec601cb26401879bd4fd7bb1d1ad32b9a6a388cc67637c1bd5342b",
    "audit_store.py": "fd76fccc5396f91558aa6b03977835f73726b864699484a07bee5032a4676069",
    "test_audit_contracts.py": "76ae70dde4e849b2c5bf24e7666be7d515a41718d16bb0f3e1903af101c1c9a1",
}
PROTOCOL = {"dataset": "legalbench-rag", "split": "mini", "mode": "retrieval",
            "documents": 714, "queries": 776, "k": 5, "joined_token_budget": 4096,
            "filename_profile": "neutral"}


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
    require(isinstance(relative, str) and not Path(relative).is_absolute(), "Expected a pinned relative path")
    result = (root / relative).resolve()
    require(result != root and root in result.parents, "Pinned path escapes root: " + relative)
    return result


def write(path, value):
    path = Path(path)
    with path.open("w", encoding="utf-8") as stream:
        stream.write(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
        stream.flush()
        import os
        os.fsync(stream.fileno())


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *map(str, args)])


def load_plan(path, expected_sha=None):
    path = Path(path).resolve()
    plan = read(path)
    require(plan.get("draft") is False and plan.get("execution_authorized") is True,
            "A draft or unauthorized plan cannot execute")
    if expected_sha is not None:
        require(sha(path) == expected_sha, "Authorized plan SHA256 differs")
    require(plan["schema"] == "ai-memory-book-round9-legal-official-v1", "Wrong official-stage plan")
    require(plan["upstream_commit"] == UPSTREAM_COMMIT, "Upstream revision changed")
    require(plan["provider"] == {"module": PROVIDER_MODULE, "name": PROVIDER_NAME,
                                  "adapter_version": ADAPTER_VERSION}, "Undeclared provider")
    require(plan["candidate_implementation"] == IMPLEMENTATION, "Undeclared candidate implementation")
    require(plan["protocol"] == PROTOCOL, "Official protocol changed")
    require(plan["maximum_official_runs"] == 1 and plan["maximum_paid_model_calls"] == 0,
            "Single fresh, model-free official execution required")
    require(plan["minimum_free_disk_bytes"] == 8 * 1024**3 and plan["workflow_timeout_minutes"] == 45,
            "Frozen resource bounds changed")
    require(plan["process_timeouts_seconds"] == {
        "install": 600, "audit-contracts": 60, "host-contracts": 60, "provider-contracts": 600,
        "official-cli": 900, "response-audit": 600, "store-audit": 180}, "Process timeouts changed")
    for key in ("reference_rows", "baseline_rows", "guard_reference_rows", "reference_summary",
                "split_path", "document_receipts"):
        require(plan[key] in plan["evidence_hashes"], "Unpinned evidence path: " + key)
    archive = plan["data_archive"]
    require(archive["sha256"] == ARCHIVE_SHA and archive["bytes"] == ARCHIVE_BYTES and
            archive["zip_members"] == 725 and archive["uncompressed_bytes"] == 90400636,
            "Original public dataset archive identity changed")
    require(plan["auditors_copied_unchanged"] == AUDITOR_ORIGINALS, "Frozen auditors changed")
    require(plan["registration"] == "wrapper-only; upstream initializer bytes unchanged",
            "Undeclared registry adaptation")
    return plan


def verify_project_files(plan, *, committed=True):
    for field in ("source_hashes", "evidence_hashes"):
        require(plan[field], "Missing complete " + field)
        for relative, expected in plan[field].items():
            source = child(ROOT, relative)
            require(not source.is_symlink() and source.is_file() and sha(source) == expected,
                    "Frozen project/evidence changed: " + relative)
            if committed:
                require(git(ROOT, "show", "HEAD:" + relative) == source.read_bytes(),
                        "Project/evidence bytes differ from published HEAD: " + relative)
    required = {str((HERE / name).relative_to(ROOT)) for name in
                ("audit_common.py", "audit_official.py", "audit_store.py", "host.py", "run_official.py",
                 "runtime_identity.py", "test_audit_contracts.py", "test_host_contracts.py",
                 "test_provider_contracts.py", "test_batched_portable.py")}
    required |= set(COPIES) | {"setup.py", "pyproject.toml", "benchmarks/run_amb_current_contracts.py",
                              "benchmarks/amb_current_contracts_setup.py", "tests/test_amb_sections_batched.py",
                              ".github/workflows/leaderboard-round9-legal-official.yml"}
    require(required <= set(plan["source_hashes"]), "Official source/host/test closure incomplete")
    for name, expected in AUDITOR_ORIGINALS.items():
        require(sha(HERE / name) == expected, "Original Round7 auditor was altered: " + name)
    portable = (ROOT / "tests/test_amb_sections_batched.py").read_text()
    for old, new in (
        ("    from benchmarks import amb_sections_batched_core as batched",
         "    from memory_bench.memory import ai_memory_book_sections_batched_core as batched"),
        ("    from benchmarks.amb_sections_batched_provider import AIMemoryBookSectionsBatchedProvider",
         "    from memory_bench.memory.ai_memory_book_sections_batched import AIMemoryBookSectionsBatchedProvider"),
    ):
        require(portable.count(old) == 1, "Portable candidate test import adaptation changed")
        portable = portable.replace(old, new)
    require((HERE / "test_batched_portable.py").read_text() == portable,
            "Portable13 tests differ beyond the two declared package import paths")
    core = ROOT / "src/memory_book"
    actual = {str(path.relative_to(core)) for path in core.rglob("*")
              if path.is_file() and path.suffix in {".py", ".c", ".h"}}
    require(actual == set(plan["core_source_hashes"]), "Current native core source closure incomplete")
    for relative, expected in plan["core_source_hashes"].items():
        path = child(core, relative)
        require(sha(path) == expected, "Current MemoryBook source changed: " + relative)
        if committed:
            require(git(ROOT, "show", "HEAD:src/memory_book/" + relative) == path.read_bytes(),
                    "Native core differs from published HEAD: " + relative)


def loaded_module_origins(upstream):
    origins = {}
    for name, module in sorted(sys.modules.items()):
        if name == "memory_book" or name.startswith("memory_book."):
            allowed = ROOT / "src/memory_book"
        elif name == "memory_bench" or name.startswith("memory_bench."):
            allowed = Path(upstream) / "src/memory_bench"
        elif name.startswith("benchmarks.amb_") or name == "benchmarks.run_amb_current_contracts":
            allowed = ROOT / "benchmarks"
        else:
            continue
        origin = getattr(module, "__file__", None)
        require(origin is not None, "Required module has no file origin: " + name)
        path = Path(origin).resolve()
        require(path.is_relative_to(allowed.resolve()), "Loaded module comes from another runtime: " + name)
        origins[name] = {"path": str(path), "sha256": sha(path)}
    return origins


def verify_sources(plan, upstream, *, verify_git=True):
    """Bind current native sources and unchanged official CLI/loader/scorer."""
    upstream = Path(upstream).resolve()
    verify_project_files(plan)
    required_upstream = {
        "src/memory_bench/memory/__init__.py", "src/memory_bench/memory/ai_memory_book.py",
        "src/memory_bench/memory/ai_memory_book_sections.py",
        "src/memory_bench/memory/ai_memory_book_routed.py", "src/memory_bench/memory/ai_memory_book_passage.py",
        "src/memory_bench/memory/ai_memory_book_sections_v2.py",
        "src/memory_bench/memory/ai_memory_book_sections_guard_core.py",
        "src/memory_bench/memory/ai_memory_book_sections_guarded.py",
        "src/memory_bench/dataset/knowledge.py", "src/memory_bench/dataset/knowledge_data.py",
        "src/memory_bench/dataset/base.py", "src/memory_bench/models.py",
        "src/memory_bench/modes/retrieval.py", "src/memory_bench/utils.py",
        "src/memory_bench/runner.py", "src/memory_bench/cli.py",
    }
    require(required_upstream <= set(plan["upstream_source_hashes"]), "Official upstream source closure incomplete")
    for field in ("upstream_source_hashes", "upstream_setup_modified_sha256", "upstream_test_hashes"):
        require(plan[field], "Missing upstream source/test pins: " + field)
        for relative, expected in plan[field].items():
            source = child(upstream, relative)
            require(not source.is_symlink() and sha(source) == expected, "Actual upstream bytes changed: " + relative)
    require({entry["source"]: entry["target"] for entry in plan["provider_files"]} == COPIES and
            len(plan["provider_files"]) == 3, "Exactly shared-core/batched-core/batched-provider must be added")
    for entry in plan["provider_files"]:
        source, target = child(ROOT, entry["source"]), child(upstream, entry["target"])
        require(plan["source_hashes"][entry["source"]] == entry["sha256"] == sha(source) == sha(target),
                "Distributed provider differs from current source: " + entry["target"])
    if verify_git:
        require(git(upstream, "rev-parse", "HEAD").decode().strip() == UPSTREAM_COMMIT,
                "Fresh upstream checkout revision changed")
        patch = git(upstream, "diff", "--binary", "HEAD")
        require(hashlib.sha256(patch).hexdigest() == plan["optional_import_patch_sha256"],
                "Tracked changes differ from the original optional-import patch")
        unknown = git(upstream, "ls-files", "--others", "--exclude-standard").decode().splitlines()
        require({path for path in unknown if path.startswith(("src/", "tests/"))} == set(COPIES.values()),
                "Undeclared source/test injection in official runtime")
        expected_sources = set(plan["upstream_source_hashes"]) | set(plan["upstream_setup_modified_sha256"])
        require(set(git(upstream, "ls-tree", "-r", "--name-only", "HEAD", "src").decode().splitlines())
                == expected_sources, "Pinned upstream source manifest is incomplete")
        require(set(git(upstream, "ls-tree", "-r", "--name-only", "HEAD", "tests").decode().splitlines())
                == set(plan["upstream_test_hashes"]), "Pinned upstream test manifest is incomplete")
    import memory_book
    from memory_book import _native, _text_backend
    require(Path(memory_book.__file__).resolve() == ROOT / "src/memory_book/__init__.py",
            "Actual MemoryBook is not the current editable project")
    require(_text_backend.BACKEND_NAME == "native" and
            isinstance(_native.__spec__.loader, importlib.machinery.ExtensionFileLoader) and
            Path(_native.__file__).resolve().is_relative_to(ROOT / "src/memory_book"),
            "Current compiled native extension is required")
    provider = importlib.import_module(PROVIDER_MODULE)
    expected = upstream / COPIES["benchmarks/amb_sections_batched_provider.py"]
    require(Path(provider.__file__).resolve() == expected, "Provider is not the exact AMB package copy")
    require(provider.ADAPTER_VERSION == ADAPTER_VERSION and provider.core.IMPLEMENTATION == IMPLEMENTATION and
            provider.core.POLICY == "guard-frontload-150", "Candidate identity or frozen guard policy changed")
    loaded_module_origins(upstream)
    return {"project_sources": len(plan["source_hashes"]), "evidence_files": len(plan["evidence_hashes"]),
            "upstream_sources": len(plan["upstream_source_hashes"]),
            "upstream_tests_and_fixtures": len(plan["upstream_test_hashes"]),
            "patched_optional_modules": len(plan["upstream_setup_modified_sha256"]),
            "distributed_provider_files": 3, "current_core_sources": len(plan["core_source_hashes"]),
            "native_backend": _text_backend.BACKEND_NAME, "native_path": str(Path(_native.__file__).resolve()),
            "native_sha256": sha(_native.__file__), "provider_module": str(expected)}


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
    query_digest = digest({"queries": [query.__dict__ for query in queries], "gold_spans": dataset.suite("mini").spans})
    require(query_digest == plan["original_queries_and_gold_sha256"], "Original question/gold/order changed")
    receipts = read_rows(child(ROOT, plan["document_receipts"]))
    require(len(receipts) == 714, "Original full source receipt population changed")
    for doc, receipt in zip(documents, receipts, strict=True):
        require(receipt["document_id"] == doc.id and
                receipt["content_sha256"] == hashlib.sha256(doc.content.encode()).hexdigest(),
                "Original source content receipt differs: " + doc.id)
    return dataset, documents, queries


def project(user_id):
    return "amb_" + hashlib.sha256(json.dumps(user_id, ensure_ascii=False).encode()).hexdigest()
