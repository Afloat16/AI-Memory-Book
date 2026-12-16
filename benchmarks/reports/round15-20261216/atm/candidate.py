"""Only formatted document strings and questions enter the index process."""

import json
import re
import sys
from datetime import date

from memory_book.document_index import Document, DocumentIndex


def document(n, text):
    match = re.search(r"^Timestamp: (\d{4}-\d\d-\d\d)", text, re.MULTILINE)
    return Document(str(n), text, date.fromisoformat(match[1]) if match else None)


def rank(texts, queries):
    if any(type(text) is not str for text in texts + queries):
        raise TypeError("only strings are permitted")
    rows = []
    with DocumentIndex(document(n, t) for n, t in enumerate(texts)) as index:
        for q in queries:
            rows.append([int(hit.document.key) for hit in index.search(q, limit=50)])
    return rows


if __name__ == "__main__":
    json.dump({"candidate": rank(*json.load(sys.stdin))}, sys.stdout)
