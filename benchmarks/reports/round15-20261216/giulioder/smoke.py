"""Offline clock-free MCP smoke and fresh-namespace checks. Does not start Claude Code."""

import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from adapters.ai_memory_book.adapter import AIMemoryBookAdapter
from harness.adapters.base import CorpusManifest
from harness.adapters.registry import AdapterRegistry
from harness.corpus_names import neutral_stem
from harness.instructions import assert_shared_protocol


def require(condition, message):
    if not condition:
        raise ValueError(message)


def raises(kind, fn):
    try:
        fn()
    except kind:
        return
    raise ValueError(f"expected {kind}")


async def smoke(path):
    source = path / "corpus"
    (source / "sessions" / "unseen").mkdir(parents=True)
    (source / "distractors").mkdir()
    key = "sessions/unseen/raw.jsonl"
    events = [
        {
            "role": "user",
            "content": "Where is the amaranth courier?",
            "ts": "2025-01-01T09:00:00Z",
        },
        {
            "role": "assistant",
            "content": "",
            "ts": "2025-01-01T09:00:40Z",
            "tool_name": "example",
            "tool_input": "locate",
            "tool_result": "amaranth courier pickup at cedar desk" + chr(0),
        },
    ]
    (source / key).write_text(
        "".join(json.dumps(row) + "\n" for row in events), encoding="utf8"
    )
    (source / "distractors" / "other.jsonl").write_text(
        json.dumps(
            {
                "role": "user",
                "content": "Choose the playful kite.",
                "ts": "2025-01-03T09:00:00Z",
            }
        )
        + "\n",
        encoding="utf8",
    )
    bundle = path / "base.md"
    bundle.write_bytes(b"Neutral bundle.\n\n")
    adapter = AIMemoryBookAdapter(path / "cache", bundle)
    registry = AdapterRegistry()
    registry.register(adapter)
    manifest = CorpusManifest.build(source)
    for ns in ["..", "/abs", "one/two", "-new"]:
        raises(ValueError, lambda ns=ns: adapter.ingest(manifest, ns))
    raises(RuntimeError, lambda: adapter.build(path / "absent", "unused"))
    old = os.environ.pop("AI_MEMORY_BOOK_VENV")
    try:
        raises(RuntimeError, lambda: adapter.ingest(manifest, "missing"))
    finally:
        os.environ["AI_MEMORY_BOOK_VENV"] = old
    result = adapter.ingest(manifest, "first")
    require(result.sessions_offered == result.items_stored == 2, "count")
    raises(FileExistsError, lambda: adapter.ingest(manifest, "first"))
    spec = adapter.build(path / "run1", "first")
    other = adapter.build_for_task(
        path / "run2", "first", "example", "unrelated user prompt"
    )
    require(spec.config_dir_digest == other.config_dir_digest, "unstable MCP digest")
    require(
        Path(spec.mcp_config).read_bytes() == Path(other.mcp_config).read_bytes(),
        "MCP config drift",
    )
    require(
        Path(spec.append_system_prompt_file).read_bytes().endswith(bundle.read_bytes()),
        "altered bundle",
    )
    assert_shared_protocol({adapter.name: adapter.shared_instruction()})
    require(
        registry.signals()[adapter.name].mcp_tool_prefixes
        == (spec.memory_tool_prefix,),
        "gate",
    )
    (source / key).write_text("changed", encoding="utf8")
    raises(ValueError, lambda: adapter.ingest(manifest, "tampered"))
    raises(RuntimeError, lambda: adapter.build(path / "failed", "tampered"))
    server = json.loads(Path(spec.mcp_config).read_bytes())["mcpServers"]["memory-book"]
    async with (
        stdio_client(StdioServerParameters(**server)) as (reader, writer),
        ClientSession(reader, writer) as session,
    ):
        await session.initialize()
        tools = [tool.name for tool in (await session.list_tools()).tools]
        require(len(tools) == 7 and "remember_session" not in tools, "unexpected tools")
        require(
            {spec.memory_tool_prefix + t for t in tools}
            == set(spec.extra_allowed_tools),
            "allowlist",
        )
        answer = await session.call_tool("recall_memory", {"query": "amaranth courier"})
        require(not answer.isError, "MCP error")
        content = json.loads(answer.content[0].text)
        require("cedar desk" in content["context"], "tool result missing")
        ref = content["results"][0]["source_refs"][0]
        require(
            ref["session_id"] == neutral_stem(key) and ref["project"] == "workspace",
            "source identity",
        )
        require(
            "unseen" not in content["context"]
            and "raw.jsonl" not in content["context"],
            "nonneutral metadata",
        )
        blocked = await session.call_tool(
            "recall_memory", {"query": "amaranth courier", "project": "outside"}
        )
        require(blocked.isError, "project escape")
    print(
        "MCP smoke passed, seven read-only tools, tagged source, scope, feed, isolation and instruction checks."
    )


with tempfile.TemporaryDirectory() as tmp:
    asyncio.run(smoke(Path(tmp)))
