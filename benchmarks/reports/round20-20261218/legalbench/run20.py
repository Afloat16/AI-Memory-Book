from access import *
for part in ('modes',):
    pkg = f'memory_bench.{part}'
    module = types.ModuleType(pkg)
    module.__path__=[str(Path(memory_bench.__file__).parent / part)]
    sys.modules[pkg] = module
    setattr(memory_bench,part,module)
from memory_bench.modes.retrieval import RetrievalMode
class GeminiUnavailable:
    def __init__(self, *args, **kwargs):
        raise RuntimeError("No judge is installed or permitted")
judge = types.ModuleType('memory_bench.judge')
judge.GeminiJudge = GeminiUnavailable
sys.modules['memory_bench.judge'] = judge
from memory_bench.runner import EvalRunner
if __name__=='__main__':
    from memory_bench.memory.ai_memory_book_heading import AIMemoryBookHeadingProvider
    runner=EvalRunner(output_dir=Path(sys.argv[1]))
    summary=runner.run(dataset=LegalBenchRagDataset(),split='mini',memory=AIMemoryBookHeadingProvider(),mode=RetrievalMode())
    print('TOTAL',summary.accuracy,summary.correct)
