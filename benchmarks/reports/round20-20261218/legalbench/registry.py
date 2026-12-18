"""Run just the AI-Memory-Book provider tests with the real isolated registry subset."""
import ast
import sys
import unittest
from pathlib import Path
import memory_bench.memory as memory


def check(root):
    path = root / 'src/memory_bench/memory/__init__.py'
    tree = ast.parse(path.read_text())
    isolated = []
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module.startswith('ai_memory_book'):
            isolated.append(node)
        elif isinstance(node, ast.AnnAssign) and node.target.id == 'REGISTRY':
            entries = [(k, v) for k, v in zip(node.value.keys, node.value.values, strict=True)
                       if k.value.startswith("ai-memory-book")]
            isolated.append(ast.Assign(targets=[node.target], value=ast.Dict(
                keys=[k for k, _ in entries], values=[v for _, v in entries])))
    exec(compile(ast.fix_missing_locations(ast.Module(body=isolated,type_ignores=[])),str(path),'exec'), vars(memory))
    assert memory.REGISTRY['ai-memory-book-heading'].__name__ == 'AIMemoryBookHeadingProvider'
    suite = unittest.defaultTestLoader.discover(str(root / 'tests'), pattern='test_ai_memory_book*.py')
    result = unittest.TextTestRunner().run(suite)
    return result.wasSuccessful()


if __name__ == '__main__':
    sys.exit(not check(Path(sys.argv[1])))
