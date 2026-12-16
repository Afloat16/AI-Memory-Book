"""Exercise an installed development wheel against a disposable synthetic archive."""

import argparse
import json
import subprocess
import sys
import tempfile
from importlib import import_module
from importlib.metadata import version
from pathlib import Path


def check(expression, message):
    if not expression:
        raise ValueError(message)


def exercise(backend):
    import memory_book
    from memory_book._text_backend import BACKEND_NAME

    binary = Path(sys.executable).with_name("memory-book")
    check(sys.flags.isolated, "run with python -I")
    check(sys.prefix != sys.base_prefix, "expected a disposable venv")
    check(Path(memory_book.__file__).is_relative_to(sys.prefix), "unexpected package")
    check(BACKEND_NAME == backend, "unexpected backend")
    check(version("ai-memory-book") == "0.14.0.dev1", "unexpected package version")
    for name in (
        "document_index",
        "topic_recall",
        "topic_catalog",
        "source_routing",
        "preference_ledger",
        "ordered_notes",
    ):
        import_module("memory_book." + name)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        db = root / "archive.sqlite"
        session = "synthetic"
        query = "收货地址"

        def run(*args):
            command = [binary, "--db", db, *args]
            return subprocess.check_output(command, cwd=root, text=True)

        check(run("--version").strip() == version("ai-memory-book"), "wrong CLI")
        for project, city in (("garden", "苏州"), ("lab", "杭州")):
            record = {
                "project": project,
                "session_id": session,
                "messages": [
                    {"role": "assistant", "content": "收货地址在南京。"},
                    {"role": "user", "content": f"收货地址在{city}。"},
                ],
            }
            source = root / (project + ".json")
            source.write_text(json.dumps(record), encoding="utf-8")
            run("import", "--format", "canonical", source)

        def lookup(project):
            return json.loads(run("search-messages", query, "--project", project))

        def text(project):
            (hit,) = lookup(project)
            return hit["text"]

        check(text("lab") == "收货地址在杭州。", "scope or author mismatch")
        args = ("recall", query, "--project", "lab", "--json")
        normal = json.loads(run(*args))
        focused = json.loads(run(*args, "--focus-topic"))
        check("topic" not in normal and "topic" in focused, "unexpected opt-in")
        for result in (normal, focused):
            check(bool(result["results"]), "expected evidence")
            payload = json.dumps(result, ensure_ascii=False)
            check("杭州" in payload and "苏州" not in payload, "project leak")
        run("delete-session", "lab", session, "--yes")
        check(lookup("lab") == [], "deleted session remained visible")
        check(text("garden") == "收货地址在苏州。", "cross-project deletion")
    print(version("ai-memory-book"), backend, "ok")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backend", choices=["native", "python"])
    exercise(parser.parse_args().backend)
