"""Require the measured provider commit, tracked source tree and loaded native module."""
import argparse
from pathlib import Path
import subprocess

COMMIT = "aeb81a1e6021219d57b400f06710dee8f674cbd5"
SOURCE_TREE = "abca2255f4471ec5f5d541cc0a47e60abd685b85"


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
