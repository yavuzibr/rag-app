"""Arama katmanı: dense (embedding) + BM25 (anahtar kelime) -> RRF birleştirme -> çeşitlilik.

    soru ─┬─ dense_search  (bge-m3, Chroma) ─┐
          └─ keyword_search (BM25)          ─┴─ rrf_fuse ─ diversify ─ top-k
"""
import re
from functools import lru_cache

from config import TOP_K, FETCH_K, MAX_CHUNKS_PER_DOC, RETRIEVAL_MODE, RRF_K
from indexing import embed, get_collection
from bm25 import BM25

# Soru açıkça geçmişi soruyorsa ("2024'te", "önceden") eski sürümler de aranır.
# Aksi halde status filtresi sadece güncel dokümanları getirir.
HISTORY_INTENT = re.compile(
    r"\b(20(1\d|2[0-4])|previous(ly)?|former(ly)?|old(er)?|used to|in the past|archived|superseded)\b",
    re.IGNORECASE)


def asks_about_history(question: str) -> bool:
    return bool(HISTORY_INTENT.search(question))


def _where(only_current: bool):
    return {"status": "current"} if only_current else None


# ---------- 1. Dense (anlam) araması ----------
def dense_search(question: str, k: int, only_current: bool) -> list[dict]:
    result = get_collection().query(query_embeddings=embed([question]), n_results=k,
                                    where=_where(only_current))
    return [
        {"chunk_id": cid, "text": doc, "metadata": meta, "distance": dist}
        for cid, doc, meta, dist in zip(result["ids"][0], result["documents"][0],
                                        result["metadatas"][0], result["distances"][0])
    ]


# ---------- 2. BM25 (anahtar kelime) araması ----------
@lru_cache(maxsize=2)
def _bm25_index(only_current: bool):
    # Chroma'daki chunk'lardan bir kez kurulur, sonra hafızada tutulur
    data = get_collection().get(where=_where(only_current), include=["documents", "metadatas"])
    return data["ids"], data["documents"], data["metadatas"], BM25(data["documents"])


def keyword_search(question: str, k: int, only_current: bool) -> list[dict]:
    ids, docs, metas, bm25 = _bm25_index(only_current)
    scores = bm25.scores(question)
    best = sorted(range(len(ids)), key=lambda i: -scores[i])[:k]
    return [{"chunk_id": ids[i], "text": docs[i], "metadata": metas[i], "bm25": scores[i]}
            for i in best if scores[i] > 0]


# ---------- 3. Reciprocal Rank Fusion ----------
def rrf_fuse(rankings: dict[str, list[dict]], k: int = RRF_K) -> list[dict]:
    """Farklı ölçekteki skorları (mesafe vs. BM25) toplamak anlamsız; sıraları birleştiririz.
    Her listede r. sıradaki chunk 1 / (k + r) puan alır, puanlar toplanır."""
    fused = {}
    for name, results in rankings.items():
        for rank, chunk in enumerate(results, start=1):
            entry = fused.setdefault(chunk["chunk_id"], {**chunk, "score": 0.0, "ranks": {}})
            entry["score"] += 1 / (k + rank)
            entry["ranks"][name] = rank
    return sorted(fused.values(), key=lambda c: -c["score"])


# ---------- 4. Çeşitlilik ----------
def diversify(chunks: list[dict], top_k: int, max_per_doc: int | None) -> list[dict]:
    """Bir dokümanın top-k'yı doldurmasını engeller (tek doküman baskınlığı, bkz. Q021)."""
    if not max_per_doc:
        return chunks[:top_k]
    picked, per_doc = [], {}
    for c in chunks:
        doc = c["metadata"]["source_file"]
        if per_doc.get(doc, 0) < max_per_doc:
            picked.append(c)
            per_doc[doc] = per_doc.get(doc, 0) + 1
        if len(picked) == top_k:
            break
    return picked


# ---------- Hepsi bir arada ----------
def retrieve(question: str, k: int = TOP_K, only_current: bool | None = None,
             mode: str = RETRIEVAL_MODE, max_per_doc: int | None = MAX_CHUNKS_PER_DOC) -> list[dict]:
    """only_current=None -> sorudan karar verilir (geçmişi soruyorsa eski sürümler de dahil)."""
    if only_current is None:
        only_current = not asks_about_history(question)

    dense = dense_search(question, FETCH_K, only_current)
    if mode == "hybrid":
        candidates = rrf_fuse({"dense": dense, "bm25": keyword_search(question, FETCH_K, only_current)})
    elif mode == "dense":
        candidates = dense
    else:
        raise ValueError(f"Bilinmeyen retrieval modu: {mode}")
    return diversify(candidates, k, max_per_doc)
