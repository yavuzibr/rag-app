import json
import sys

from config import ROOT_DIR, TOP_K, RETRIEVAL_MODE, MAX_CHUNKS_PER_DOC
from retrieval import retrieve, asks_about_history
from chunking import load_manifest
from router import route

EVAL_PATH = ROOT_DIR / "eval" / "eval_set.jsonl"


def load_eval_set() -> list[dict]:
    """Sadece kaynak dosyaları şu an projede MEVCUT olan soruları alır.
    Yeni doküman ekledikçe değerlendirilen soru sayısı kendiliğinden artar."""
    questions = [json.loads(line) for line in EVAL_PATH.open(encoding="utf-8")]
    return [q for q in questions
            if all((ROOT_DIR / f).exists() for f in q["source_files"])]


def required_sources(q: dict) -> set[str]:
    """Eski (superseded) dokümanlar zorunlu kaynak sayılmaz, çünkü sistem onları bilerek filtreliyor.
    İstisna: soru açıkça geçmişi soruyorsa ("2024'te ne kadardı?") eski sürümler de aranır ve beklenir."""
    if asks_about_history(q["question"]):
        return set(q["source_files"])
    manifest = load_manifest()
    return {f for f in q["source_files"] if manifest.get(f, {}).get("status") != "superseded"}


def first_hit_rank(retrieved_files: list[str], expected: set[str]) -> int | None:
    """Beklenen dosyadan gelen İLK chunk'ın sırası (1'den başlar). Hiç yoksa None."""
    for rank, f in enumerate(retrieved_files, start=1):
        if f in expected:
            return rank
    return None


def recall(retrieved_files: list[str], expected: set[str]) -> float:
    """Beklenen dosyaların yüzde kaçı getirilen sonuçlarda var?"""
    return len(expected & set(retrieved_files)) / len(expected)


if __name__ == "__main__":
    # Ablation için: python src/eval_retrieval.py dense nodiv
    mode = "dense" if "dense" in sys.argv else RETRIEVAL_MODE
    max_per_doc = None if "nodiv" in sys.argv else MAX_CHUNKS_PER_DOC
    print(f"Ayarlar: mode={mode}, max_per_doc={max_per_doc}, top_k={TOP_K}")

    questions = load_eval_set()
    # Cevapsızlar ve SQL yoluna giden sorular retrieval'da ölçülmez (onlar eval_answers.py'de ölçülür)
    answerable = [q for q in questions if q["source_files"] and route(q["question"]) == "docs"]
    skipped = len(questions) - len(answerable)
    print(f"Değerlendirilen: {len(answerable)} soru (+{skipped} cevapsız veya SQL sorusu, atlandı)\n")

    ranks, recalls = [], []
    for q in answerable:
        chunks = retrieve(q["question"], k=TOP_K, mode=mode, max_per_doc=max_per_doc)
        retrieved_files = [c["metadata"]["source_file"] for c in chunks]
        expected = required_sources(q)

        rank = first_hit_rank(retrieved_files, expected)
        rec = recall(retrieved_files, expected)
        ranks.append(rank)
        recalls.append(rec)

        flag = "  <-- eksik" if rec < 1 else ""
        print(f"{q['id']}  sıra={rank if rank else '✗':<2}  recall={rec:>4.0%}  "
              f"[{q['question_type']}]  {q['question'][:50]}{flag}")
        if rec < 1:
            for f in sorted(expected - set(retrieved_files)):
                print(f"         bulunamayan: {f}")

    n = len(ranks)
    for k in (1, 3, TOP_K):
        hits = sum(1 for r in ranks if r and r <= k)
        print(f"\nHit@{k}: {hits}/{n} = {hits / n:.0%}", end="")
    print(f"\nMRR      : {sum(1 / r for r in ranks if r) / n:.3f}")
    print(f"Recall@{TOP_K} : {sum(recalls) / n:.0%}")
