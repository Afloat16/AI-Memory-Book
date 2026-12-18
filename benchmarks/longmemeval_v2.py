"""AI-Memory-Book retrieval backend for the unmodified LongMemEval-V2 harness.

This module does not answer questions or score predictions. Register the backend
in the upstream Memory registry, or use its CLI shim to run upstream run_eval.
The adapter itself needs only the standard library and AI-Memory-Book.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import importlib
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
from typing import Any
import warnings

from memory_book import MemoryBook
from memory_book.evidence_pack import recall as recall_complete_turn
from memory_book.store import normalize_session


MEMORY_TYPE = "ai_memory_book"
PROJECT = "longmemeval-v2"
UPSTREAM_COMMIT = "2cc8c540bdb87fe6761629b585e727e1c4704520"
SCHEMA_VERSION = 1
DEFAULTS = {
    "budget_chars": 24000,
    "limit": 20,
    "segmentation": "adaptive",
    "max_page_chars": 1600,
    "min_page_chars": 400,
    "image_policy": "reject",
    "packing": "native",
}


class TextOnlyMemoryWarning(UserWarning):
    """The explicitly selected text-only backend cannot inspect screenshots."""


def _text(value: Any, name: str, *, optional: bool = False) -> str | None:
    if optional and value is None:
        return None
    if not isinstance(value, str) or "\x00" in value:
        raise ValueError(f"{name} must be a string without NUL")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as exc:
        raise ValueError(f"{name} must be valid UTF-8") from exc
    return value


def _nonempty(value: Any, name: str) -> str:
    value = _text(value, name)
    if not value.strip():
        raise ValueError(f"{name} must be non-empty")
    return value


def normalize_params(memory_params: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(memory_params, dict):
        raise ValueError("memory_params must be an object")
    unknown = set(memory_params) - DEFAULTS.keys()
    if unknown:
        raise ValueError(f"Unknown memory parameters: {sorted(unknown)}")
    params = {**DEFAULTS, **memory_params}
    for key, lower, upper in (("budget_chars", 0, 100000), ("limit", 1, 50),
                              ("max_page_chars", 128, 100000),
                              ("min_page_chars", 0, params["max_page_chars"])):
        value = params[key]
        if type(value) is not int or not lower <= value <= upper:
            raise ValueError(f"{key} must be an integer in [{lower}, {upper}]")
    if not isinstance(params["segmentation"], str) or params["segmentation"] not in {"adaptive", "turn", "session"}:
        raise ValueError("segmentation must be adaptive, turn, or session")
    if not isinstance(params["image_policy"], str) or params["image_policy"] not in {"reject", "text_only"}:
        raise ValueError("image_policy must be reject or explicitly text_only")
    if not isinstance(params["packing"], str) or params["packing"] not in {"native", "complete_turn", "complete_turn_fast", "state_trace"}:
        raise ValueError("packing must be native, complete_turn, complete_turn_fast, or state_trace")
    return params


def trajectory_sessions(trajectory: dict[str, Any], *,
                        _traces: list | None = None) -> tuple[str, list[dict], int]:
    """Allowlist the released public states schema and upstream legacy schema.

    Only original trajectory fields enter the index. QA answers, evidence labels,
    question types, arbitrary metadata, and nested annotations are never copied.
    Each state is its own source session to avoid the core's per-session size cap
    for long trajectories. The original state order and step remain in the text.
    """
    if not isinstance(trajectory, dict):
        raise ValueError("trajectory must be an object")
    trajectory_id = _nonempty(trajectory.get("id"), "trajectory.id")
    outcome = _text(trajectory.get("outcome"), "trajectory.outcome", optional=True)
    public = "states" in trajectory
    states = trajectory.get("states" if public else "content")
    if not isinstance(states, list) or not states:
        raise ValueError("trajectory states/content must be a non-empty list")
    if public:
        goal = _text(trajectory.get("goal"), "trajectory.goal")
        start_url = _nonempty(trajectory.get("start_url"), "trajectory.start_url")
    else:
        metadata = trajectory.get("metadata")
        if not isinstance(metadata, dict):
            raise ValueError("legacy trajectory.metadata must be an object")
        raw_goal = metadata.get("original_goal")
        if isinstance(raw_goal, list):
            goal = " ".join(x.strip() for x in raw_goal if isinstance(x, str) and x.strip())
        else:
            goal = raw_goal.strip() if isinstance(raw_goal, str) else ""
        goal = _text(goal or "<goal not found>", "trajectory goal")
        start_url = None
    identity = hashlib.sha256(trajectory_id.encode("utf-8")).hexdigest()
    base = {
        "project": PROJECT,
        "project_name": "LongMemEval-V2 evaluation haystack",
        "task_id": identity,
        "task_title": goal[:480] or "Trajectory",
        # The public schema has no wall-clock timestamp. This neutral value is
        # storage metadata only; query() explicitly disables recency ordering.
        "created_at": "1970-01-01T00:00:00+00:00",
    }
    sessions = []
    screenshots = 0
    for index, state in enumerate(states):
        if not isinstance(state, dict):
            raise ValueError(f"state {index} must be an object")
        url = _nonempty(state.get("url"), f"state {index} url")
        if start_url is None:
            start_url = url
        action = _text(state.get("action"), f"state {index} action", optional=True)
        thought = _text(state.get("thought", state.get("thoughts")) if public
                        else state.get("thoughts"), f"state {index} thought", optional=True)
        observation = state if public else state.get("observation")
        if not isinstance(observation, dict):
            raise ValueError(f"state {index} observation must be an object")
        text = _text(observation.get("accessibility_tree", observation.get("text"))
                     if public else observation.get("text"), f"state {index} text")
        screenshot = _text(observation.get("screenshot"),
                           f"state {index} screenshot", optional=True)
        if screenshot is not None:
            _nonempty(screenshot, f"state {index} screenshot")
            screenshots += 1
        step = state.get("step")
        if type(step) is not int:
            step = state.get("state_index") if public else index
        if type(step) is not int:
            step = index
        if step < 0:
            raise ValueError(f"state {index} step must be non-negative")
        if _traces is not None:
            _traces.append((f"{identity}/state/{index}", trajectory_id, index, step, action))
        header = f"Trajectory: {trajectory_id}\nState index: {index}\nStep: {step}\nURL: {url}"
        parts = ["Observed page:\n" + text]
        if action is not None:
            parts.append("Action:\n" + action)
        if thought is not None:
            parts.append("Agent thoughts:\n" + thought)
        sessions.append({**base, "session_id": f"{identity}/state/{index}",
                         "title": f"State {index}: {url}"[:480],
                         "messages": [{"role": "user", "content": header},
                                      {"role": "assistant", "content": "\n\n".join(parts)}]})
    overview = f"Trajectory: {trajectory_id}\nGoal: {goal}\nStart URL: {start_url}"
    if outcome is not None:
        overview += "\nOutcome: " + outcome
    sessions.insert(0, {**base, "session_id": f"{identity}/overview",
                        "title": "Trajectory overview",
                        "messages": [{"role": "user", "content": overview}]})
    # Validate the entire trajectory before any writes, including core limits.
    return trajectory_id, [normalize_session(row) for row in sessions], screenshots


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _pack_state_trace(book: MemoryBook, result: dict, budget: int) -> None:
    """Trade opaque session headers for UI provenance without changing any excerpt.

    The recorded action belongs to this state. Never infer a *next* action,
    parse an action from untrusted page text, or split an action to make it fit.
    """
    info = result["packing"] = {"version": "state-trace-v1", "states": [], "fallback": None}
    blocks = []
    first = {}
    for hit in result["results"]:
        sessions = {ref["session_id"] for ref in hit["source_refs"]}
        if len(sessions) != 1:
            info["fallback"] = "ambiguous-source"
            return
        session = sessions.pop()
        label = f"[{hit['id']}]"
        if not session.endswith("/overview"):
            row = book.db.execute(
                "SELECT trajectory,idx,step,action FROM lme_state_trace WHERE session=?",
                (session,)).fetchone()
            if row is None:
                raise ValueError("Missing state provenance")
            identity, index, step, action = row
            label += f" Trajectory: {identity} | State index: {index} | Step: {step}"
            first.setdefault(session, (len(blocks), action))
        blocks.append([label, hit["text"]])
    remaining = budget - sum(len(h) + len(t) + 1 for h, t in blocks) - 2 * max(0, len(blocks) - 1)
    if remaining < 0:
        info["fallback"] = "headers-over-budget"
        return
    for session, (pos, action) in first.items():
        extra = "\nRecorded action:\n" + action if action else ""
        include = bool(extra) and len(extra) <= remaining
        if include:
            blocks[pos][0] += extra
            remaining -= len(extra)
        info["states"].append({"session_id": session, "page_id": result["results"][pos]["id"],
                               "action_included": include})
    result["context"] = "\n\n".join(h + "\n" + t for h, t in blocks)


class MemoryBookBackend:
    """An independent private SQLite archive per upstream Memory instance.

    Connections are opened inside each operation, so a shared upstream haystack
    can safely be queried from worker threads. Connection overhead is included
    in the upstream query-latency measurement. No user's archive is opened.
    """

    memory_type = MEMORY_TYPE

    def __init__(self, memory_params: dict[str, Any]):
        self.memory_params = normalize_params(memory_params)
        self._temporary = tempfile.TemporaryDirectory(prefix="ai-memory-book-lme-v2-")
        self._db_path = Path(self._temporary.name) / "memory.sqlite3"
        self._lock = threading.RLock()
        self._local = threading.local()
        self._inserted_ids: dict[str, int] = {}
        self._omitted_screenshots = 0
        self._warned_images = False
        self._closed = False
        self._failed = False
        with self._book():
            pass

    @property
    def memory_config(self) -> dict[str, Any]:
        return {"memory_type": self.memory_type, "memory_params": dict(self.memory_params)}

    @classmethod
    def reconcile_loaded_memory_config(cls, saved_config, requested_config):
        if saved_config.get("memory_type") != cls.memory_type:
            raise ValueError("Saved memory type does not match this backend")
        saved = normalize_params(saved_config["memory_params"])
        if requested_config is not None:
            if (requested_config.get("memory_type") != cls.memory_type
                    or normalize_params(requested_config["memory_params"]) != saved):
                raise ValueError("Saved and requested memory settings differ; rebuild memory")
        return {"memory_type": cls.memory_type, "memory_params": saved}

    def _book(self) -> MemoryBook:
        return MemoryBook(self._db_path, cache_size=0, **{
            key: self.memory_params[key]
            for key in ("segmentation", "max_page_chars", "min_page_chars")
        })

    def _check_open(self) -> None:
        if self._closed or self._failed:
            raise RuntimeError("Memory backend is closed or failed during insertion")

    def _image_notice(self) -> None:
        if not self._warned_images:
            warnings.warn("Explicit text_only memory: screenshots and query images are not "
                          "analyzed or retrieved. The official harness still sends query "
                          "images to its reader. Report this modality limitation.",
                          TextOnlyMemoryWarning, stacklevel=3)
            self._warned_images = True

    def insert(self, trajectory: dict[str, Any]) -> None:
        traces = [] if self.memory_params["packing"] == "state_trace" else None
        trajectory_id, sessions, screenshot_count = trajectory_sessions(trajectory, _traces=traces)
        with self._lock:
            self._check_open()
            if trajectory_id in self._inserted_ids:
                raise ValueError(f"Duplicate trajectory insert: {trajectory_id}")
            if screenshot_count and self.memory_params["image_policy"] == "reject":
                raise ValueError("Trajectory has screenshots; choose image_policy=text_only "
                                 "explicitly to run the documented text-only backend")
            if screenshot_count:
                self._image_notice()
            try:
                with self._book() as book:
                    for session in sessions:
                        book.ingest(session)
                    if traces is not None:
                        with book.db:
                            book.db.execute("""CREATE TABLE IF NOT EXISTS lme_state_trace (
                                session TEXT PRIMARY KEY, trajectory TEXT NOT NULL,
                                idx INTEGER NOT NULL, step INTEGER NOT NULL, action TEXT)""")
                            book.db.executemany("INSERT INTO lme_state_trace VALUES (?,?,?,?,?)",
                                                traces)
            except BaseException:
                # The core commits each source separately. Never serve a
                # partially indexed trajectory if a later source write fails.
                self._failed = True
                raise
            self._inserted_ids[trajectory_id] = len(sessions)
            self._omitted_screenshots += screenshot_count

    def query(self, query: str, query_image: str | None = None) -> list[dict[str, str]]:
        _nonempty(query, "query")
        if query_image is not None:
            _nonempty(query_image, "query_image")
        with self._lock:
            self._check_open()
            if query_image is not None:
                if self.memory_params["image_policy"] == "reject":
                    raise ValueError("Image query unsupported; choose text_only explicitly")
                self._image_notice()
            with self._book() as book:
                options = {"project": PROJECT,
                           "budget_chars": self.memory_params["budget_chars"],
                           "limit": self.memory_params["limit"], "use_cache": False,
                           "temporal": "relevance"}
                if self.memory_params["packing"] == "complete_turn_fast":
                    from memory_book.evidence_pack_fast import recall as recall_complete_turn_fast
                    result = recall_complete_turn_fast(book, query, **options)
                elif self.memory_params["packing"] == "complete_turn":
                    result = recall_complete_turn(book, query, **options)
                else:
                    result = book.recall(query, **options)
                    if self.memory_params["packing"] == "state_trace":
                        _pack_state_trace(book, result, self.memory_params["budget_chars"])
            self._local.metadata = {
                "adapter": MEMORY_TYPE, "image_policy": self.memory_params["image_policy"],
                "packing": self.memory_params["packing"],
                "packing_diagnostics": deepcopy(result.get("packing", {})),
                "omitted_screenshots": self._omitted_screenshots,
                "query_image_used_for_retrieval": False,
                "query_image_present": query_image is not None,
                "source_page_ids": [hit["id"] for hit in result["results"]],
                "source_refs": [ref for hit in result["results"] for ref in hit["source_refs"]],
            }
            return [{"type": "text", "value": result["context"]}] if result["context"].strip() else []

    def post_query_hook(self, *, query: str, query_image: str | None,
                        memory_context: list[dict[str, str]]) -> dict[str, Any]:
        return deepcopy(getattr(self._local, "metadata", {}))

    def _save_backend(self, output_dir: Path) -> None:
        with self._lock:
            self._check_open()
            target = Path(output_dir) / "memory_book.sqlite3"
            if target.exists():
                raise FileExistsError(f"Refusing to overwrite memory snapshot: {target}")
            with self._book() as book, sqlite3.connect(target) as saved:
                book.db.backup(saved)
            state = {"schema_version": SCHEMA_VERSION, "database_sha256": _sha256(target),
                     "inserted_ids": self._inserted_ids,
                     "omitted_screenshots": self._omitted_screenshots}
            (Path(output_dir) / "memory_book_state.json").write_text(
                json.dumps(state, indent=2) + "\n", encoding="utf-8")

    def _load_backend(self, input_dir: Path) -> None:
        with self._lock:
            self._check_open()
            if self._inserted_ids:
                raise RuntimeError("Load requires a fresh backend")
            source = Path(input_dir) / "memory_book.sqlite3"
            state = json.loads((Path(input_dir) / "memory_book_state.json").read_text(encoding="utf-8"))
            ids = state.get("inserted_ids")
            count = state.get("omitted_screenshots")
            if (state.get("schema_version") != SCHEMA_VERSION or not isinstance(ids, dict)
                    or any(not isinstance(k, str) or not k or type(v) is not int or v < 2
                           for k, v in ids.items())
                    or type(count) is not int or count < 0
                    or state.get("database_sha256") != _sha256(source)):
                raise ValueError("Invalid or damaged memory snapshot")
            try:
                with sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True) as saved:
                    with sqlite3.connect(self._db_path) as destination:
                        saved.backup(destination)
                with self._book() as book:
                    projects = book.projects()
                    if ids and self.memory_params["packing"] == "state_trace":
                        count_rows = book.db.execute("SELECT COUNT(*) FROM lme_state_trace").fetchone()[0]
                        if count_rows != sum(ids.values()) - len(ids):
                            raise ValueError("Snapshot state count mismatch")
                    if (book.stats()["sessions"] != sum(ids.values())
                            or any(row["id"] != PROJECT for row in projects)):
                        raise ValueError("Snapshot source count or scope mismatch")
            except BaseException:
                self._failed = True
                raise
            self._inserted_ids = dict(ids)
            self._omitted_screenshots = count
            if count:
                if self.memory_params["image_policy"] == "reject":
                    self._failed = True
                    raise ValueError("A text-only snapshot requires image_policy=text_only")
                self._image_notice()

    def close(self) -> None:
        with self._lock:
            if not self._closed:
                self._closed = True
                self._temporary.cleanup()


def register_with_upstream():
    """Return a genuine upstream Memory subclass, registered without source edits.

    Import errors from missing upstream dependencies deliberately propagate;
    a stand-in harness must never masquerade as the official evaluator.
    """
    memory_api = importlib.import_module("memory_modules.memory")
    existing = memory_api.MEMORY_TYPES.get(MEMORY_TYPE)
    if existing is not None:
        if not issubclass(existing, MemoryBookBackend):
            raise RuntimeError(f"Upstream memory type already registered: {MEMORY_TYPE}")
        return existing

    class AIMemoryBookMemory(MemoryBookBackend, memory_api.Memory):
        def __init__(self, memory_params):
            memory_api.Memory.__init__(self, memory_params)
            MemoryBookBackend.__init__(self, memory_params)

    return memory_api.register_memory(AIMemoryBookMemory)


def run_upstream(upstream: Path, memory_params: dict[str, Any], argv: list[str]) -> None:
    """Add only a memory factory to run_eval; use all upstream model/scoring code."""
    root = Path(upstream).resolve()
    if not (root / "evaluation" / "run_eval.py").is_file():
        raise FileNotFoundError(f"Missing upstream evaluation/run_eval.py under {root}")
    if any(arg == "--method" or arg.startswith("--method=") for arg in argv):
        raise ValueError("The shim selects --method ai_memory_book; omit --method")
    params = normalize_params(memory_params)
    sys.path.insert(0, str(root))
    try:
        register_with_upstream()
        memory_api = importlib.import_module("memory_modules.memory")
        runner = importlib.import_module("evaluation.run_eval")
        if (Path(runner.__file__).resolve() != root / "evaluation" / "run_eval.py"
                or Path(memory_api.__file__).resolve() != root / "memory_modules" / "memory.py"):
            raise RuntimeError("A different upstream package is already imported")
        old_factory, old_methods, old_argv = runner.build_memory_config, runner.METHODS, sys.argv

        def factory(args, data_root):
            if args.method == MEMORY_TYPE:
                return {"memory_type": MEMORY_TYPE, "memory_params": dict(params)}
            return old_factory(args, data_root)

        try:
            runner.METHODS = set(old_methods) | {MEMORY_TYPE}
            runner.build_memory_config = factory
            sys.argv = [str(root / "evaluation" / "run_eval.py"),
                        "--method", MEMORY_TYPE, "--reader-api-key-env", "READER_API_KEY", *argv]
            args = runner.parse_args()
            output = Path(args.output_dir).expanduser().resolve()
            if output.exists() and (not output.is_dir() or any(output.iterdir())):
                raise FileExistsError(f"Use a new output directory for each run: {output}")
            runner.main()
        finally:
            runner.build_memory_config, runner.METHODS, sys.argv = old_factory, old_methods, old_argv
    finally:
        sys.path.remove(str(root))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", type=Path, required=True,
                        help="Checkout of xiaowu0162/LongMemEval-V2")
    parser.add_argument("--memory-params", type=Path,
                        help="JSON object of retrieval parameters; image_policy defaults to reject")
    parser.add_argument("upstream_args", nargs=argparse.REMAINDER,
                        help="After --, pass the official run_eval arguments (omit --method)")
    args = parser.parse_args(argv)
    params = json.loads(args.memory_params.read_text(encoding="utf-8")) if args.memory_params else {}
    forwarded = args.upstream_args
    if forwarded[:1] == ["--"]:
        forwarded = forwarded[1:]
    run_upstream(args.upstream, params, forwarded)


if __name__ == "__main__":
    main()
