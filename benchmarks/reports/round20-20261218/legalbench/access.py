"""Import the unmodified upstream loader, scorer and provider without the optional LLM service registry."""
from pathlib import Path
import sys, types
import memory_bench
for part in ('dataset', 'memory'):
    pkg = f'memory_bench.{part}'
    module = types.ModuleType(pkg)
    module.__path__=[str(Path(memory_bench.__file__).parent / part)]
    sys.modules[pkg] = module
    setattr(memory_bench,part,module)
from memory_bench.dataset.knowledge import LegalBenchRagDataset
from memory_bench.memory.ai_memory_book_sections_batched import AIMemoryBookSectionsBatchedProvider
if __name__=='__main__':
    d=LegalBenchRagDataset()
    docs=d.load_documents('mini')
    qs=d.load_queries('mini')
    print(len(docs),len(qs),qs[0].query,qs[201].query,qs[401].query,qs[601].query)
