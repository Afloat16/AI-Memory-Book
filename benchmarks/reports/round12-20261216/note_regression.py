"""Authored development probe: invalidating the best hit cannot starve a live note."""
import argparse
import importlib.util
import json
from pathlib import Path
import tempfile

from benchmarks.current_evidence import CurrentEvidence
from memory_book._text_backend import BACKEND_NAME


def load_previous(path):
    spec = importlib.util.spec_from_file_location("previous_current_evidence", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.CurrentEvidence


def probe(cls, variant, number):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        index = cls(root)
        try:
            query = f"shipment batch{number} walnut cabinet"
            for key, text in [
                ("primary.md", query + " cabinet cabinet walnut"),
                ("secondary.md", query + ": collect at noon"),
            ]:
                (root / key).write_text(text, encoding="utf8")
                index.sync_note(key)
            before = index.search(query, "note", limit=2)[1]
            if len(before) != 2:
                raise RuntimeError("two live note precondition failed")
            first, second = before
            path = root / first[0]
            if variant == "changed":
                path.write_text("unindexed replacement", encoding="utf8")
            elif variant == "deleted":
                path.unlink()
            elif variant == "non_utf8":
                path.write_bytes(b"\xff")
            elif variant == "symlink":
                path.unlink()
                path.symlink_to(root / second[0])
            expected = first if variant == "healthy" else second
            try:
                _, actual = index.search(query, "note")
            except (UnicodeError, ValueError, OSError) as exc:
                return {"pass": False, "error": type(exc).__name__}
            return {"pass": actual == [expected],
                    "empty": not actual, "citations": len(actual)}
        finally:
            index.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", type=Path, required=True)
    args = ap.parse_args()
    previous = load_previous(args.baseline)
    rows = []
    for variant in ("healthy", "changed", "deleted", "non_utf8", "symlink"):
        for number in range(12):
            for label, cls in (("previous", previous), ("candidate", CurrentEvidence)):
                rows.append({"variant": variant, "case": number, "arm": label,
                             **probe(cls, variant, number)})
    groups = {}
    for row in rows:
        key = f'{row["variant"]}/{row["arm"]}'
        group = groups.setdefault(key, {"passed": 0, "total": 0, "errors": 0})
        group["passed"] += row["pass"]
        group["total"] += 1
        group["errors"] += "error" in row
    print(json.dumps({"backend": BACKEND_NAME, "groups": groups, "rows": rows}, indent=2))


if __name__ == "__main__":
    main()
