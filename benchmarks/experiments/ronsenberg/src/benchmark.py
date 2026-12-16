"""Registration for the upstream amb.systems group."""

from typing import ClassVar

from amb.base import Benchmark

from .memory import BookMemory
from .toolset import BookSearchToolset


class BookBenchmark(Benchmark):
    """Use the local provider and the harness's standard callbacks."""

    name: ClassVar[str] = BookMemory.name
    system_class = BookMemory
    search_toolset_class = BookSearchToolset
