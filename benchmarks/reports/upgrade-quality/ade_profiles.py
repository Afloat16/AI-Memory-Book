"""Public, local ADEBench profiles for one opt-in retrieval policy each.

Only lookup changes. Each policy returns its ordinary Python context through
the upstream adapter's unchanged text door. Scope, writes and metadata come
from the same upstream methods. The retrieval module receives no case data.
"""
from functools import partial

from adebench.ai_memory_book import AiMemoryBookAdapter

from memory_book import __version__, current_snapshot, fact_recall


class _Policy:
    def __init__(self, book, module):
        self._book = book
        self.recall = partial(module.recall, book)

    def __getattr__(self, name):
        return getattr(self._book, name)


class Native(AiMemoryBookAdapter):
    """Ordinary lookup with the provider version of this checkout."""

    policy = None

    def __init__(self):
        super().__init__()
        if self.policy is not None:
            self.book = _Policy(self.book, self.policy)

    def health_report(self):
        info, notes = super().health_report()
        info["provider_version"] = __version__
        if self.policy is not None:
            info["door"] = self.policy.__name__ + ".recall context or CLI no-evidence text"
            notes.append("Nondefault retrieval for single-valued settings using session dates.")
        if self.policy is fact_recall:
            info.update(pool_limit=16, pool_chars=9600)
        return info, notes

    def update_trace(self):
        return {"mechanism": "ordinary writes, lookup via " +
                (self.policy.__name__ if self.policy is not None else "native recall")}


class Snapshot(Native):
    """Opt-in current_snapshot. Native budget and limit."""

    policy = current_snapshot


class Facts(Native):
    """Opt-in fact_recall. 16 slots, 9,600 characters before final selection."""

    policy = fact_recall
