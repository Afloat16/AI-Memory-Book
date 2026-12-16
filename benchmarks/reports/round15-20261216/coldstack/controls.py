"""Offline disk-source regression checks for one selected provider checkout."""

import json
import sys
import tempfile
from pathlib import Path

provider = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(provider), str(provider / "src")]

from benchmarks.current_evidence import CurrentEvidence
from memory_book._text_backend import BACKEND_NAME


def trial(root, defect):
    # The winner is determined by the provider, not by the file name.
    evidence = CurrentEvidence(root)
    try:
        request = "library courier catalog"
        for i, statement in enumerate(
            [
                "Library catalog courier pickup is at the entrance.",
                "Courier updates about the library catalog arrive on Friday.",
                "The library catalog courier needs a receipt from the desk.",
            ]
        ):
            path = root / f"note-{i}.md"
            path.write_text("\n " + statement + "\n", encoding="utf8")
            evidence.sync_note(path.name)
        original = evidence.search(request, "note", limit=3)[1]
        if len(original) != 3 or evidence.search(request, "note")[1] != original[:1]:
            raise ValueError("unstable source ordering")
        first, second, third = original
        stale = root / first[0]
        limit = 1
        expected = [second]
        if defect == "unchanged":
            expected = [first]
        elif defect == "removed":
            stale.unlink()
        elif defect == "overwritten":
            stale.write_text("This is now a different note.", encoding="utf8")
        elif defect == "bad_encoding":
            stale.write_bytes(b"\xff")
        elif defect == "symlink":
            stale.unlink()
            stale.symlink_to(second[0])
        elif defect == "invalid_second":
            (root / second[0]).unlink()
            expected, limit = [first, third], 2
        elif defect == "all_removed":
            for key, *_ in original:
                (root / key).unlink()
            expected = []
        else:
            raise ValueError(defect)
        try:
            text, cites = evidence.search(request, "note", limit=limit)
        except (UnicodeDecodeError, ValueError) as exc:
            return type(exc).__name__
        if cites != expected:
            return "incomplete" if all(c in expected for c in cites) else "wrong source"
        if text != "\n\n".join(
            f"{key}:{lo}-{hi}\n{body}" for key, lo, hi, body in expected
        ):
            return "wrong text"
        for key, lo, hi, body in cites:
            source = root / key
            if source.is_symlink() or source.read_text(encoding="utf8").splitlines()[
                lo - 1 : hi
            ] != [" " + body]:
                return "wrong span"
        return "ok"
    finally:
        evidence.close()


cases = [
    "unchanged",
    "removed",
    "overwritten",
    "bad_encoding",
    "symlink",
    "invalid_second",
    "all_removed",
]
results = {}
for case in cases:
    with tempfile.TemporaryDirectory() as folder:
        results[case] = trial(Path(folder), case)
print(
    json.dumps({"backend": BACKEND_NAME, "controls": results}, indent=2, sort_keys=True)
)
