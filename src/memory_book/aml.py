"""Textual/Coding Add/Search adapter for Agent Memory Leaderboard.

All retrieval uses MemoryBook. The sidecar database is only a request ledger
and cross-process write lock; it has no search index or ranking implementation.
Run ``python -m memory_book.aml --help`` for the standalone HTTP entry point.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import ipaddress
import json
import os
import socket
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .store import MAX_SESSION_CHARS, MemoryBook, normalize_session

MAX_BODY_BYTES = 32 * 1024 * 1024
LEDGER_APPLICATION_ID = 0x414D4C42
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


class ContractError(ValueError):
    """A safe, client-visible contract error."""

    def __init__(self, reason: str, status: int = 422):
        super().__init__(reason)
        self.status = status


def _string(value: Any, name: str, maximum: int = 4096) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > maximum or "\0" in value:
        raise ContractError(f"{name} must be nonempty text of at most {maximum} characters without NUL")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise ContractError(f"{name} must be valid UTF-8 text") from None
    # Identifiers are deliberately not stripped or case folded: AML requires
    # byte-for-byte identity and distinct user scopes must never be merged.
    return value


def _object(value: Any, fields: set[str], required: set[str]) -> dict:
    if not isinstance(value, dict):
        raise ContractError("request must be a JSON object")
    if not required <= value.keys():
        raise ContractError("missing required fields: " + ", ".join(sorted(required - value.keys())))
    if value.keys() - fields:
        raise ContractError("unexpected request fields")
    return value


def _timestamp(value: Any) -> str:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ContractError("timestamp must be an integer in Unix milliseconds")
    try:
        return (_EPOCH + timedelta(milliseconds=value)).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    except (OverflowError, ValueError):
        raise ContractError("timestamp is outside the supported calendar range") from None


def _identity(prefix: str, value: str) -> str:
    return prefix + hashlib.sha256(value.encode("utf-8")).hexdigest()


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _add_payload(payload: Any) -> dict:
    names = {"request_id", "messages", "user_id", "session_id"}
    obj = _object(payload, names, names)
    result = {key: _string(obj[key], key) for key in ("request_id", "user_id", "session_id")}
    messages = obj["messages"]
    if not isinstance(messages, list) or not 1 <= len(messages) <= 50_000:
        raise ContractError("messages must contain between 1 and 50000 messages")
    checked = []
    total = 0
    for message in messages:
        item = _object(message, {"role", "content", "timestamp"}, {"role", "content"})
        if item["role"] not in ("user", "assistant"):
            raise ContractError("message role must be user or assistant")
        content = _string(item["content"], "message content", MAX_SESSION_CHARS)
        clean = {"role": item["role"], "content": content}
        if "timestamp" in item:
            _timestamp(item["timestamp"])
            clean["timestamp"] = item["timestamp"]
        total += len(content) + (80 if "timestamp" in item else 0)
        if total > MAX_SESSION_CHARS:
            raise ContractError("messages exceed the MemoryBook session size limit", 413)
        checked.append(clean)
    return {**result, "messages": checked}


def _search_payload(payload: Any) -> dict:
    obj = _object(payload, {"query", "user_id", "top_k", "options"}, {"query", "user_id", "top_k"})
    query, user = _string(obj["query"], "query", 8000), _string(obj["user_id"], "user_id")
    top_k = obj["top_k"]
    if isinstance(top_k, bool) or not isinstance(top_k, int) or not 1 <= top_k <= 1000:
        raise ContractError("top_k must be an integer between 1 and 1000")
    if "options" in obj:
        options = obj["options"]
        if not isinstance(options, list) or len(options) > 1000:
            raise ContractError("options must be an array of at most 1000 strings")
        for option in options:
            _string(option, "option", 8000)
    # Choice labels are not evidence and never enter the index or query.
    return {"query": query, "user_id": user, "top_k": top_k}


class AMLAdapter:
    """A synchronous, persistent adapter; safe to share between HTTP threads.

    Use a dedicated database, not a personal conversation database. Each Add
    request is one immutable core session; chunks sharing a source session
    share a core chapter. This preserves earlier chunks without re-ingesting
    an ever-growing conversation on every incremental Add.
    """

    def __init__(self, db_path: str | Path, *, budget_chars: int = 100_000, page_chars: int = 900,
                 packing: str = "native", distinct_evidence: bool = False):
        if str(db_path) == ":memory:":
            raise ValueError("AML requires a persistent database path")
        if isinstance(budget_chars, bool) or not isinstance(budget_chars, int) or not 256 <= budget_chars <= 100_000:
            raise ValueError("budget_chars must be between 256 and 100000")
        if isinstance(page_chars, bool) or not isinstance(page_chars, int) or not 128 <= page_chars <= 100_000:
            raise ValueError("page_chars must be between 128 and 100000")
        if packing not in ("native", "complete_turn", "complete_turn_fast"):
            raise ValueError("packing must be native, complete_turn, or complete_turn_fast")
        self.path = Path(db_path).expanduser().resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.ledger_path = self.path.with_name(self.path.name + ".aml-state.sqlite3")
        self.budget_chars, self.page_chars = budget_chars, page_chars
        if not isinstance(distinct_evidence, bool):
            raise ValueError("distinct_evidence must be boolean")
        self.distinct_evidence = distinct_evidence
        self.packing = packing
        with self._book():
            pass
        with closing(self._ledger()) as ledger, ledger:
            ledger.execute("BEGIN IMMEDIATE")
            app = ledger.execute("PRAGMA application_id").fetchone()[0]
            version = ledger.execute("PRAGMA user_version").fetchone()[0]
            if app not in (0, LEDGER_APPLICATION_ID) or version not in (0, 1):
                raise ValueError("unsupported AML request ledger")
            tables = ledger.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            if app == 0 and tables:
                raise ValueError("refusing to use another application's database as the AML ledger")
            ledger.execute("CREATE TABLE IF NOT EXISTS users (user_id TEXT PRIMARY KEY, project_id TEXT NOT NULL UNIQUE)")
            ledger.execute("""CREATE TABLE IF NOT EXISTS requests (
                user_id TEXT NOT NULL REFERENCES users(user_id), request_id TEXT NOT NULL,
                digest TEXT NOT NULL, memory_session_id TEXT NOT NULL, source_created_at TEXT,
                PRIMARY KEY(user_id,request_id), UNIQUE(user_id,memory_session_id))""")
            ledger.execute(f"PRAGMA application_id={LEDGER_APPLICATION_ID}")
            ledger.execute("PRAGMA user_version=1")

    def _book(self) -> MemoryBook:
        book = MemoryBook(self.path, max_page_chars=self.page_chars,
                          min_page_chars=min(400, self.page_chars), cache_size=0)
        # A successful Add promises durable writes, including after power loss.
        book.db.execute("PRAGMA synchronous=FULL")
        return book

    def _ledger(self) -> sqlite3.Connection:
        ledger = sqlite3.connect(self.ledger_path, timeout=10)
        ledger.row_factory = sqlite3.Row
        ledger.execute("PRAGMA foreign_keys=ON")
        ledger.execute("PRAGMA synchronous=FULL")
        return ledger

    def add(self, payload: Any) -> dict:
        request = _add_payload(payload)
        digest = hashlib.sha256(_canonical(request).encode("utf-8")).hexdigest()
        project = _identity("aml_user_", request["user_id"])
        external = _identity("aml_request_", request["request_id"])
        timestamps = [m["timestamp"] for m in request["messages"] if "timestamp" in m]
        source_time = _timestamp(min(timestamps)) if timestamps else None
        source = {
            "project": project, "project_name": "AML memory",
            "session_id": external,
            "task_id": _identity("aml_session_", request["session_id"]),
            "task_title": "AML source session", "title": "AML chunk " + digest,
            "messages": [{"role": m["role"], "content": (
                f"[source timestamp: {_timestamp(m['timestamp'])}; unix_ms={m['timestamp']}]\n"
                if "timestamp" in m else "") + m["content"]} for m in request["messages"]],
        }
        if source_time is not None:
            source["created_at"] = source_time

        # This separate transaction serializes Add across threads/processes
        # without nesting a transaction around MemoryBook.ingest(). The core
        # commits first. If a crash happens before the ledger commit, the next
        # replay recognizes the immutable source and completes the ledger.
        ledger = self._ledger()
        try:
            with ledger:
                ledger.execute("BEGIN IMMEDIATE")
                owner = ledger.execute("SELECT user_id FROM users WHERE project_id=?", (project,)).fetchone()
                if owner is not None and owner["user_id"] != request["user_id"]:
                    raise ContractError("memory scope collision", 409)
                ledger.execute("INSERT OR IGNORE INTO users VALUES (?,?)", (request["user_id"], project))
                previous = ledger.execute("SELECT digest FROM requests WHERE user_id=? AND request_id=?",
                                          (request["user_id"], request["request_id"])).fetchone()
                if previous is not None and previous["digest"] != digest:
                    raise ContractError("request_id was already used with different content", 409)
                with self._book() as book:
                    try:
                        existing = book.get_session(project, external)
                    except KeyError:
                        existing = None
                    if existing is not None:
                        expected = normalize_session(source)
                        expected["created_at"] = expected["created_at"] or existing["created_at"]
                        if existing != expected:
                            raise ContractError("request_id was already used with different content", 409)
                    else:
                        book.ingest(source)
                    ledger.execute("INSERT OR IGNORE INTO requests VALUES (?,?,?,?,?)",
                                   (request["user_id"], request["request_id"], digest, external, source_time))
        finally:
            ledger.close()
        return {"success": True, **{key: request[key] for key in ("request_id", "user_id", "session_id")}}

    def search(self, payload: Any) -> dict:
        request = _search_payload(payload)
        ledger = self._ledger()
        try:
            user = ledger.execute("SELECT project_id FROM users WHERE user_id=?", (request["user_id"],)).fetchone()
            if user is None:
                return {"data": []}
            project = user["project_id"]
            with self._book() as book:
                limit = min(request["top_k"], 50)
                # Overfetch only within the existing page and character caps.
                candidates = min(50, 3 * limit) if self.distinct_evidence else limit
                options = dict(project=project, limit=candidates, budget_chars=self.budget_chars,
                               temporal="relevance", use_cache=False)
                if self.packing in ("complete_turn", "complete_turn_fast"):
                    if self.packing == "complete_turn_fast":
                        from .evidence_pack_fast import recall as recall_complete_turns
                    else:
                        from .evidence_pack import recall as recall_complete_turns
                    recalled = recall_complete_turns(book, request["query"],
                                                     candidate_limit=max(20, candidates), **options)
                else:
                    recalled = book.recall(request["query"], **options)
            hits = recalled["results"]
            if not hits:
                return {"data": []}
            # Validate every candidate, including pages that may be dropped.
            for hit in hits:
                refs = hit["source_refs"]
                if not refs or any(ref["project"] != project for ref in refs):
                    raise RuntimeError("MemoryBook returned evidence outside its requested scope")
            sessions = list(dict.fromkeys(hit["source_refs"][0]["session_id"] for hit in hits))
            placeholders = ",".join("?" for _ in sessions)
            timestamps = dict(ledger.execute(
                "SELECT memory_session_id, source_created_at FROM requests "
                f"WHERE user_id=? AND memory_session_id IN ({placeholders})",
                (request["user_id"], *sessions)))
            data = []
            seen = set()
            for hit in hits:
                stamp = timestamps.get(hit["source_refs"][0]["session_id"])
                if self.distinct_evidence:
                    identity = (hit["text"], stamp)
                    if identity in seen:
                        continue
                    seen.add(identity)
                item = {"id": hit["id"], "content": hit["text"]}
                if stamp is not None:
                    item["created_at"] = stamp
                data.append(item)
                if len(data) == limit:
                    break
            return {"data": data}
        finally:
            ledger.close()


def _unique_object(pairs: list[tuple[str, Any]]) -> dict:
    value = {}
    for key, item in pairs:
        if key in value:
            raise ContractError("duplicate JSON object keys", 400)
        value[key] = item
    return value


def _invalid_constant(_: str) -> None:
    raise ContractError("non-finite JSON numbers are not supported", 400)


def _loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class _AMLServer(ThreadingHTTPServer):
    daemon_threads = True

    def get_request(self):
        request, address = super().get_request()
        request.settimeout(30)
        return request, address


def make_server(db_path: str | Path, host: str = "127.0.0.1", port: int = 8000, *,
                api_key: str | None = None, allow_unauthenticated_smoke: bool = False,
                budget_chars: int = 100_000, page_chars: int = 900,
                packing: str = "native", distinct_evidence: bool = False) -> ThreadingHTTPServer:
    """Create an unstarted server. Terminate HTTPS and rate limits at a proxy.

    Unauthenticated operation is explicitly limited to local smoke tests.
    A Memory System Key is shared by the platform, not by end users; user_id
    is the isolation field in the authenticated platform's requests.
    """
    if api_key is not None and (not isinstance(api_key, str) or not api_key or
                               any(not 33 <= ord(char) <= 126 for char in api_key)):
        raise ValueError("api_key must be nonempty visible ASCII without whitespace")
    if not api_key and (not allow_unauthenticated_smoke or not _loopback(host)):
        raise ValueError("set an API key; unauthenticated smoke is allowed only on loopback")
    if isinstance(port, bool) or not isinstance(port, int) or not 0 <= port <= 65535:
        raise ValueError("port must be an integer between 0 and 65535")
    adapter = AMLAdapter(db_path, budget_chars=budget_chars, page_chars=page_chars, packing=packing,
                         distinct_evidence=distinct_evidence)

    class Handler(BaseHTTPRequestHandler):
        server_version = "MemoryBookAML"
        sys_version = ""
        protocol_version = "HTTP/1.1"

        def log_message(self, format, *args):
            # No query, identifier, request body, or credential in access logs.
            pass

        def _send(self, status: int, payload: dict):
            body = _canonical(payload).encode("utf-8")
            self.close_connection = True
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Connection", "close")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def send_error(self, code, message=None, explain=None):
            self._send(code, {"detail": {"reason": "unsupported HTTP request"}})

        def _authorize(self):
            if api_key is None:
                allowed = {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}",
                           f"[::1]:{self.server.server_port}", f"{host}:{self.server.server_port}"}
                hosts = self.headers.get_all("Host", [])
                if len(hosts) != 1 or hosts[0].lower() not in allowed:
                    raise ContractError("unrecognized local Host header", 403)
                return
            authorization = self.headers.get_all("Authorization", [])
            keys = self.headers.get_all("X-Api-Key", [])
            if len(authorization) + len(keys) != 1:
                raise ContractError("exactly one valid API credential is required", 401)
            candidate = ""
            if keys:
                candidate = keys[0]
            else:
                parts = authorization[0].split(" ", 1)
                if len(parts) == 2 and parts[0].lower() in {"bearer", "token"}:
                    candidate = parts[1]
            if not hmac.compare_digest(candidate.encode("utf-8"), api_key.encode("ascii")):
                raise ContractError("invalid API credential", 401)

        def _body(self) -> dict:
            if self.headers.get_all("Transfer-Encoding", []):
                raise ContractError("Transfer-Encoding is not supported", 400)
            lengths = self.headers.get_all("Content-Length", [])
            if len(lengths) != 1 or not 1 <= len(lengths[0]) <= 9 or not lengths[0].isascii() or not lengths[0].isdigit():
                raise ContractError("one valid Content-Length is required", 411)
            size = int(lengths[0])
            if not 1 <= size <= MAX_BODY_BYTES:
                raise ContractError("request body is empty or exceeds 32 MiB", 413)
            types = self.headers.get_all("Content-Type", [])
            if len(types) != 1 or types[0].split(";", 1)[0].strip().lower() != "application/json":
                raise ContractError("Content-Type must be application/json", 415)
            try:
                raw = self.rfile.read(size)
                if len(raw) != size:
                    raise ContractError("incomplete request body", 400)
                return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object,
                                  parse_constant=_invalid_constant)
            except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
                raise ContractError("invalid UTF-8 JSON body", 400) from None

        def do_GET(self):
            if self.path == "/health":
                self._send(200, {"status": "ok"})
            else:
                self._send(404, {"detail": {"reason": "endpoint not found"}})

        def do_POST(self):
            try:
                if self.path not in {"/add", "/search"}:
                    raise ContractError("endpoint not found", 404)
                self._authorize()
                body = self._body()
                result = adapter.add(body) if self.path == "/add" else adapter.search(body)
                self._send(200, result)
            except ContractError as exc:
                self._send(exc.status, {"detail": {"reason": str(exc)}})
            except (TimeoutError, socket.timeout):
                self._send(408, {"detail": {"reason": "request timed out"}})
            except sqlite3.OperationalError:
                self._send(503, {"detail": {"reason": "memory storage temporarily unavailable"}})
            except Exception:
                self._send(500, {"detail": {"reason": "internal memory service error"}})

    server_type = _AMLServer
    if ":" in host:
        class IPv6Server(_AMLServer):
            address_family = socket.AF_INET6
        server_type = IPv6Server
    return server_type((host, port), Handler)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True, help="dedicated persistent AML MemoryBook database")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--api-key-env", default="MEMORY_BOOK_AML_API_KEY", help="environment variable containing the Memory System Key")
    parser.add_argument("--allow-unauthenticated-smoke", action="store_true", help="allow local-only unauthenticated integration tests")
    parser.add_argument("--budget-chars", type=int, default=100_000)
    parser.add_argument("--page-chars", type=int, default=900)
    parser.add_argument("--packing", choices=("native", "complete_turn", "complete_turn_fast"), default="native",
                        help="native recall (default), frozen complete-turn packing, or its opt-in equivalent execution optimization")
    parser.add_argument("--distinct-evidence", action="store_true",
                        help="keep the first occurrence of identical text at the same source time")
    args = parser.parse_args(argv)
    try:
        server = make_server(args.db, args.host, args.port, api_key=os.environ.get(args.api_key_env),
                             allow_unauthenticated_smoke=args.allow_unauthenticated_smoke,
                             budget_chars=args.budget_chars, page_chars=args.page_chars, packing=args.packing,
                             distinct_evidence=args.distinct_evidence)
    except ValueError as exc:
        parser.error(str(exc))
    print(f"AI-Memory-Book AML adapter listening on {args.host}:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
