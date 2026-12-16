"""Local development adapter only; unchanged evaluator and data."""
from functools import partial
from adebench.ai_memory_book import AiMemoryBookAdapter
from memory_book.anchored_recall import recall

class Round12Adapter(AiMemoryBookAdapter):
    def __init__(self):
        super().__init__()
        native_book = self.book
        native_recall = native_book.recall
        class NativeProxy:
            def __getattr__(self, name):
                return getattr(native_book, name)
            recall = staticmethod(native_recall)
        native_book.recall = partial(recall, NativeProxy())
