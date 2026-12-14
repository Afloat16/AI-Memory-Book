"""Register the frozen portable candidate, then invoke the unchanged AMB CLI."""
from memory_bench.memory import REGISTRY
from memory_bench.memory.ai_memory_book_sections_batched import AIMemoryBookSectionsBatchedProvider

REGISTRY[AIMemoryBookSectionsBatchedProvider.name] = AIMemoryBookSectionsBatchedProvider

if __name__ == "__main__":
    from memory_bench.cli import app
    app()
