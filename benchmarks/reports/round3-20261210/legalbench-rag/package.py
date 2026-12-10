from pathlib import Path
import hashlib,json,datetime
root=Path(__file__).parent
manifest={'frozen_at':datetime.datetime.now(datetime.UTC).isoformat(),'source_files':{n:hashlib.sha256((root/n).read_bytes()).hexdigest()for n in ['ranker.py','routing.py','split.json']},'selected_dev':'scaled-dev.json','reason':'Highest aggregate development score among frozen lexical experiments; no check split evaluated. Grouped document partition fixed before current development.'}
(root/'lexical-freeze.json').write_text(json.dumps(manifest,indent=2)+'\n')
s=(root/'ranker.py').read_text()
s=s[s.index('class Porter:'):]
s=s.replace("if missing:\n            with", "if missing:\n            if len(self.cache) + len(missing) > 65536:\n                self.cache.clear()\n                missing = list(dict.fromkeys(words))\n            with")
r=(root/'routing.py').read_text();r=r[r.index('def initials'):]
s=r+'\n'+s
imports='''"""Optional English source retrieval with section-aware lexical ranking.

Documents, questions and caller scopes are the only retrieval inputs. Porter
normalization uses SQLite's built-in tokenizer. The ranker weights section
headings, nearby matching blocks, definitions and a fixed general glossary.

This provider was selected on public development documents. It preserves the
source text and the requested joined-token and result-count limits.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from functools import lru_cache
import difflib
import json
import math
import re
import sqlite3

from memory_bench.memory.ai_memory_book import _memory_book_class, _project
from memory_bench.memory.ai_memory_book_routed import AIMemoryBookRoutedProvider
from memory_bench.memory.ai_memory_book_passage import (
    _parts, _route as old_route, _STOP, _WORD, _RELATED,
)
from memory_bench.models import Document

'''
s=imports+s
s=s.replace('    HEADER=', '    HEADER=')
prior=Path('../agent-memory-benchmark/src/memory_bench/memory/ai_memory_book_passage.py')
# Execute from legal-r3 so prior path is stable.
prior=(root.parent/'agent-memory-benchmark/src/memory_bench/memory/ai_memory_book_passage.py').read_text()
cls=prior[prior.index('class AIMemoryBookPassageProvider'):]
cls=cls.replace('AIMemoryBookPassageProvider','AIMemoryBookSectionsProvider').replace('"ai-memory-book-passage"','"ai-memory-book-sections"').replace('variant = "passage"','variant = "sections"').replace('Named-source FTS5 routing and distributed lexical excerpts from MemoryBook sessions.','Scoped source routing and section-aware Porter retrieval from MemoryBook sessions.').replace('session-passages-v1','session-sections-v1')
s+='\n\n'+cls
(root/'ai_memory_book_sections.py').write_text(s)
print(hashlib.sha256(s.encode()).hexdigest())
