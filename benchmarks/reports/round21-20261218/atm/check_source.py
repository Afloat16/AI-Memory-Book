"""Require the measured provider commit, tracked source tree and loaded native module."""
import argparse
from pathlib import Path
import subprocess

COMMIT = "f610357cdb85e23dd1f33c30ddc582932ab03f58"
SOURCE_TREE = "79be686f1f5c85d1c50137792017e8ee2f06a45b"


def verify(root):
    repo = root.resolve(strict=True)
    git = ["git", "--no-optional-locks", "-C", str(repo)]
    head, tree = subprocess.check_output(
        [*git, "rev-parse", "HEAD", "HEAD:src"], text=True
    ).splitlines()
    if head != COMMIT or tree != SOURCE_TREE:
        raise ValueError("provider checkout differs from the measured source")
    subprocess.run([*git, "diff", "--exit-code", "HEAD", "--", "src"], check=True)

    import memory_book
    import memory_book._native
    import memory_book.document_index
    for module in (memory_book, memory_book._native, memory_book.document_index):
        if not Path(module.__file__).resolve().is_relative_to(repo / "src"):
            raise ValueError("unexpected import location for " + module.__name__)
    print("Provider", head, "src", tree)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("checkout", type=Path)
    verify(parser.parse_args().checkout)
