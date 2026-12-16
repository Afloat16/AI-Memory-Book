"""Public development, native defaults plus project-local snapshot filtering.

Source ingestion and the door are inherited. The opt-in provider policy applies
literal anchors, latest single-valued declarations, corroborated release-note
suppression and exact dialogue echo filtering to returned evidence only.
"""
from functools import partial

from adebench.ai_memory_book import AiMemoryBookAdapter
from memory_book.current_snapshot import recall


class SnapshotAdapter(AiMemoryBookAdapter):
    def __init__(self):
        super().__init__()
        native = self.book

        class SnapshotBook:
            def __getattr__(self, key):
                return getattr(native, key)

            recall = staticmethod(partial(recall, native))

        self.book = SnapshotBook()

    def health_report(self):
        data, notes = super().health_report()
        data.update(door="opt-in Python current_snapshot.recall context",
                    evidence_policy="literal anchors + latest scalar settings, "
                                    "corroborated version transitions and exact prompt echo filtering")
        notes.append("Later session time can be ingestion time. Selection assumes single-valued settings.")
        return data, notes
