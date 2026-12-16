"""One native read-only verb for the question agent."""

import time
from typing import Any

from amb.agent.toolset import SearchToolset
from amb.base import Memory


class BookSearchToolset(SearchToolset):
    """Expose recall and record each attempt through the upstream callback."""

    def __init__(
        self, memory: Memory, conversation_id: str, k: int = 10, **kwargs: Any
    ) -> None:
        super().__init__(memory, conversation_id, k=k, **kwargs)
        self.add_function(self.recall, name="recall")

    def recall(self, query: str) -> list[dict]:
        """Find original conversation excerpts by lexical relevance.

        Args:
            query: Natural language text to look up in this conversation.
        """
        started = time.perf_counter()
        hits = self.memory.search(self.conversation_id, query, k=self.k)
        return self.record(hits, time.perf_counter() - started)
