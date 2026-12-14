from functools import lru_cache

import chromadb
from sentence_transformers import SentenceTransformer

from config import CHROMA_DIR, COLLECTION_NAME, DOCS_DIR, EMBEDDING_MODELS, ACTIVE_EMBEDDING
from chunking import chunk_markdown_file


@lru_cache(maxsize=1)
def get_embedder():
    # Model bir kez yüklenir, sonraki çağrılarda hafızadan gelir
    return SentenceTransformer(EMBEDDING_MODELS[ACTIVE_EMBEDDING])


def embed(texts: list[str]) -> list[list[float]]:
    vectors = get_embedder().encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return vectors.tolist()


def get_collection():
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    return client.get_or_create_collection(name=COLLECTION_NAME)


def build_index() -> int:
    chunks = [c for path in sorted(DOCS_DIR.rglob("*.md")) for c in chunk_markdown_file(path)]

    # Her seferinde sıfırdan kur: silinen/değişen chunk'lar eski haliyle kalmasın
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass  # ilk çalıştırmada koleksiyon yok, sorun değil

    collection = get_collection()
    collection.add(
        ids=[c.chunk_id for c in chunks],
        documents=[c.text for c in chunks],
        metadatas=[c.metadata for c in chunks],
        embeddings=embed([c.text for c in chunks]),
    )
    return len(chunks)


if __name__ == "__main__":
    n = build_index()
    collection = get_collection()
    print(f"{n} chunk indexlendi -> '{COLLECTION_NAME}' (kayıt sayısı: {collection.count()})")

    # Hızlı arama testi
    question = "What happens when I exceed the API rate limit?"
    result = collection.query(query_embeddings=embed([question]), n_results=3)

    print(f"\nSoru: {question}\n")
    for chunk_id, distance, meta in zip(result["ids"][0], result["distances"][0], result["metadatas"][0]):
        print(f"mesafe={distance:.3f}  {chunk_id:14}  {meta['section']}")