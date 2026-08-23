"""
Document search/retrieval tool.

Uses BM25 keyword search over the chunked, metadata-tagged corpus in
documents.py. The corpus is intentionally small (6 short source documents),
so a keyword-ranked search is more predictable and auditable than an
embedding index, and needs no external model downloads.

Access control is enforced here, not just in the system prompt: a caller with
account_id set will never see another account's agreement chunks.
"""

import re
from typing import Optional

from rank_bm25 import BM25Okapi

from .documents import DocChunk, chunks_visible_to


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


class DocumentIndex:
    def __init__(self, chunks: list[DocChunk]):
        self.chunks = chunks
        corpus = [_tokenize(f"{c.doc_title} {c.section} {c.text}") for c in chunks]
        self._bm25 = BM25Okapi(corpus) if corpus else None

    def search(self, query: str, top_k: int = 5) -> list[dict]:
        if not self.chunks or self._bm25 is None:
            return []
        scores = self._bm25.get_scores(_tokenize(query))
        ranked = sorted(zip(self.chunks, scores), key=lambda p: p[1], reverse=True)
        results = []
        for chunk, score in ranked[:top_k]:
            if score <= 0:
                continue
            results.append(_serialize(chunk, score))
        # Always return at least the top result even if BM25 score is 0,
        # so the agent isn't left with an empty result on short/odd queries.
        if not results and ranked:
            chunk, score = ranked[0]
            results.append(_serialize(chunk, score))
        return results


def _serialize(chunk: DocChunk, score: float) -> dict:
    return {
        "chunk_id": chunk.chunk_id,
        "source_file": chunk.source_file,
        "doc_title": chunk.doc_title,
        "doc_type": chunk.doc_type,
        "status": chunk.status,
        "authority_tier": chunk.authority_tier,
        "authority_label": _authority_label(chunk.authority_tier),
        "section": chunk.section,
        "text": chunk.text,
        "account_id": chunk.account_id,
        "effective_date": chunk.effective_date,
        "extra": chunk.extra,
        "relevance_score": round(float(score), 3),
    }


def _authority_label(tier: int) -> str:
    return {
        0: "SIGNED_CUSTOMER_AGREEMENT (highest authority - overrides general policy)",
        1: "CURRENT_POLICY_OR_SOP (default rule unless a signed agreement overrides it)",
        2: "CURRENT_PRODUCT_DOCUMENTATION",
        3: "DEPRECATED_DO_NOT_USE_AS_CURRENT_TRUTH",
        9: "HISTORICAL_TICKET_CONTEXT_ONLY_MAY_BE_WRONG",
    }.get(tier, "UNKNOWN")


def search_documents(query: str, account_id: Optional[str], top_k: int = 5) -> list[dict]:
    """
    Entry point used by the agent tool. account_id=None means an internal
    caller with no account restriction; a real account_id scopes out other
    customers' agreements.
    """
    visible = chunks_visible_to(account_id)
    index = DocumentIndex(visible)
    return index.search(query, top_k=top_k)
