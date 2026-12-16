"""Experimental document retrieval via MemoryBook's two SQLite page indexes.

Distinct from the bounded, citation-rendering MemoryBook.recall API. No
optional MTEB imports are needed to use the search protocol locally.
"""
from __future__ import annotations

from collections import defaultdict

from memory_book import MemoryBook
from memory_book.text import query_terms


class BookSearch:
    """One fresh in-memory archive for each indexed corpus."""

    mteb_model_meta = None  # set by ModelMeta.load_model()

    def __init__(self, model_name=None, *, literal=False, **kwargs):
        self.literal = literal
        self.book = None
        self.ids = []
        self.scope = None

    def close(self):
        if self.book is not None:
            self.book.close()
            self.book = None
        self.ids = []
        self.scope = None

    def index(self, corpus, *, task_metadata, hf_split, hf_subset,
              encode_kwargs, num_proc=None, document_prompt_type=None, **kwargs):
        self.close()
        self.book = MemoryBook(":memory:", segmentation="session", max_page_chars=2400)
        seen = set()
        try:
            for row in corpus:
                doc_id = row["id"]
                if doc_id in seen:
                    raise ValueError("duplicate corpus id")
                seen.add(doc_id)
                body = "\n".join((row.get("title") or "", row["text"])).strip()
                if not body:
                    continue
                # Corpus IDs are opaque, never placed in searchable text.
                self.book.ingest(dict(
                    project="corpus", session_id=str(len(self.ids)), title="document",
                    messages=[dict(role="user", content=body)]))
                self.ids.append(doc_id)
            self.scope = (hf_split, hf_subset)
        except BaseException:
            self.close()
            raise

    def _rank(self, query, allowed, top_k):
        # Match only original content fields. One vote per document per
        # index, with the strongest page establishing its rank.
        tokens = query_terms(query)
        if not tokens or top_k == 0 or (allowed is not None and not allowed):
            return {}
        expression = 'body : (' + ' OR '.join(
            '"' + word.replace('"', '""') + '"' for word in tokens) + ')'
        scores = defaultdict(float)
        routes = ("pages_fts",) if self.literal else ("pages_fts", "pages_stem_fts")
        for table in routes:
            rows = self.book.db.execute(f"""
                SELECT s.external_id, bm25({table}) AS distance
                FROM {table}
                JOIN pages p ON p.rid={table}.rowid
                JOIN sessions s ON s.id=p.session_pk
                WHERE {table} MATCH ?
                ORDER BY distance, p.rid
            """, (expression,))
            seen = set()
            for i, _ in rows:
                doc_id = self.ids[int(i)]
                if doc_id in seen or (allowed is not None and doc_id not in allowed):
                    continue
                seen.add(doc_id)
                scores[doc_id] += 1.0 / (60 + len(seen))
        ranked = sorted(scores, key=scores.get, reverse=True)
        return {doc: scores[doc] for doc in ranked[:top_k]}

    def search(self, queries, *, task_metadata, hf_split, hf_subset, top_k,
               encode_kwargs, top_ranked=None, num_proc=None, query_prompt_type=None,
               **kwargs):
        if self.book is None or self.scope != (hf_split, hf_subset):
            raise ValueError("call index first for this split and subset")
        if type(top_k) is not int or top_k < 0:
            raise ValueError("top_k must be a nonnegative integer")
        results = {}
        for row in queries:
            qid = row["id"]
            if qid in results:
                raise ValueError("duplicate query id")
            text = row["text"]
            if isinstance(text, list):
                text = "; ".join(
                    turn if isinstance(turn, str)
                    else f"{turn['role']}: {turn['content']}" for turn in text)
            if row.get("instruction"):
                text += " " + row["instruction"]
            allowed = None if top_ranked is None else set(top_ranked.get(qid, ()))
            results[qid] = self._rank(text, allowed, top_k)
        return results


def metadata(*, literal=False):
    """Local-only descriptor. Upstream model registration is separate."""
    from mteb.models import ModelMeta

    return ModelMeta(
        loader=BookSearch, name="Afloat16/AI-Memory-Book", model_type=["sparse"],
        revision="local_literal_1" if literal else "local_fts_rrf_1",
        loader_kwargs={"literal": True} if literal else {},
        languages=["eng-Latn"], open_weights=True,
        release_date=None, n_parameters=0, n_embedding_parameters=0,
        memory_usage_mb=None, embed_dim=None, license="mit", max_tokens=None,
        reference="https://github.com/Afloat16/AI-Memory-Book",
        similarity_fn_name=None, framework=[], use_instructions=False,
        public_training_code=None, public_training_data=None, training_datasets=None,
        citation=None, output_dtypes=None)
