"""Register the one portable guarded provider, then use the unchanged AMB CLI."""
from memory_bench.memory import REGISTRY
from memory_bench.memory.ai_memory_book_sections_guarded import AIMemoryBookSectionsGuardedProvider

REGISTRY[AIMemoryBookSectionsGuardedProvider.name] = AIMemoryBookSectionsGuardedProvider

if __name__ == "__main__":
    from memory_bench.cli import app
    app()
