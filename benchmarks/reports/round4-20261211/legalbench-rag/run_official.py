"""Register one explicit frozen candidate, then invoke the unchanged AMB CLI."""
import argparse
import importlib
import sys

from memory_bench.memory import REGISTRY
from memory_bench.cli import app


if __name__ == "__main__":
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--variant", choices=("v2", "v3"), default="v2")
    options, remaining = parser.parse_known_args()
    module = importlib.import_module(f"benchmarks.amb_sections_{options.variant}_provider")
    provider = getattr(module, f"AIMemoryBookSections{options.variant.upper()}Provider")
    REGISTRY[provider.name] = provider
    sys.argv = [sys.argv[0], *remaining]
    app()
