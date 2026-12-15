from pathlib import Path
import os
from dotenv import load_dotenv

# --- Yollar ---
# config.py src/ içinde, proje kökü bir üst klasör
ROOT_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT_DIR / "docs"
CHROMA_DIR = ROOT_DIR / "chroma_db"
TICKETS_CSV = DOCS_DIR / "support" / "support_tickets.csv"

# --- API ---
load_dotenv(ROOT_DIR / ".env")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

if not OPENROUTER_API_KEY:
    raise RuntimeError("OPENROUTER_API_KEY .env dosyasında bulunamadı")

# --- Modeller ---
LLM_MODELS = {
    "primary":    "google/gemma-4-31b-it:free",          # ID'yi doğrula
    "fallback_1": "google/gemma-4-26b-a4b-it:free",
    "fallback_2": "nvidia/nemotron-3.5-lightning:free",  # ID'yi doğrula
    "judge":      "nvidia/nemotron-3-ultra-550b-a55b:free",        # ID'yi doğrula
}

EMBEDDING_MODELS = {
    "primary":  "BAAI/bge-m3",
    "baseline": "sentence-transformers/all-MiniLM-L6-v2",
}
ACTIVE_EMBEDDING = "primary"

# --- Chunking ---
CHUNK_MAX_TOKENS = 500
CHUNK_OVERLAP_TOKENS = 50

# --- Retrieval ---
COLLECTION_NAME = f"quillstack_{ACTIVE_EMBEDDING}"
TOP_K = 5

FETCH_K = 20              # her arama yönteminden alınan aday sayısı
MAX_CHUNKS_PER_DOC = 2    # çeşitlilik: bir dokümandan en fazla bu kadar chunk
RETRIEVAL_MODE = "hybrid" # "dense" (sadece embedding) veya "hybrid" (embedding + BM25)
RRF_K = 60                # Reciprocal Rank Fusion sabiti (literatürdeki standart değer)



if __name__ == "__main__":
    print("Proje kökü :", ROOT_DIR)
    print("Docs var mı:", DOCS_DIR.exists())
    print("API key    :", "yüklendi ✓" if OPENROUTER_API_KEY else "YOK ✗")
    print("Embedding  :", EMBEDDING_MODELS[ACTIVE_EMBEDDING])