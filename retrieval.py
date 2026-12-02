"""Small fixture-backed wrapper around Haystack's existing BM25 retriever."""

from offline import enable_offline

enable_offline()

import json
import re
from pathlib import Path

from haystack import Document
from haystack.components.retrievers.in_memory import InMemoryBM25Retriever
from haystack.document_stores.in_memory import InMemoryDocumentStore

FIXTURES = Path(__file__).parent / "fixtures"
MAX_QUERY_LENGTH = 256
TOKEN_PATTERN = r"(?u)\b\w\w+\b"


def load_fixture(name: str) -> list[dict]:
    if name not in {"documents.json", "queries.json"}:
        raise ValueError("Only bundled fixtures are supported")
    rows = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    if not isinstance(rows, list):
        raise ValueError("Fixture must be a list")
    return rows


def tokens(text: str) -> set[str]:
    return set(re.findall(TOKEN_PATTERN, text.lower()))


class RetrievalAudit:
    def __init__(self, documents: list[dict]):
        seen = set()
        for row in documents:
            if not isinstance(row, dict) or any(
                not isinstance(row.get(key), str) or not row[key].strip()
                for key in ("source_id", "category", "content")
            ):
                raise ValueError("Each document needs nonempty source_id, category and content")
            if row["source_id"] in seen:
                raise ValueError(f"Duplicate source ID: {row['source_id']}")
            seen.add(row["source_id"])
        self.store = InMemoryDocumentStore(
            bm25_algorithm="BM25L", bm25_tokenization_regex=TOKEN_PATTERN
        )
        self.store.write_documents([
            Document(id=row["source_id"], content=row["content"], meta={
                "source_id": row["source_id"], "category": row["category"]
            })
            for row in sorted(documents, key=lambda row: row["source_id"])
        ])
        self.retriever = InMemoryBM25Retriever(document_store=self.store, top_k=3)

    def retrieve(self, query: str, category: str | None = None) -> dict:
        if not isinstance(query, str) or len(query) > MAX_QUERY_LENGTH:
            raise ValueError("Query must be a string of at most 256 characters")
        if category is not None and (not isinstance(category, str) or not category.strip()):
            raise ValueError("Category must be a nonempty string or None")
        query_tokens = tokens(query)
        if not query_tokens:
            return {"retrieved_ids": [], "status": "no_match"}
        filters = None
        if category is not None:
            filters = {"field": "meta.category", "operator": "==", "value": category}
        # Fetch all candidates to make score ties resolve by source ID, even at rank 3.
        candidates = self.retriever.run(
            query=query, filters=filters, top_k=max(1, self.store.count_documents())
        )["documents"]
        # This explicit lexical rule is independent of the BM25 score threshold.
        candidates = [doc for doc in candidates if query_tokens & tokens(doc.content or "")]
        candidates.sort(key=lambda doc: (-(doc.score or 0.0), doc.id))
        ids = [doc.meta["source_id"] for doc in candidates[:3]]
        return {"retrieved_ids": ids, "status": "matched" if ids else "no_match"}
