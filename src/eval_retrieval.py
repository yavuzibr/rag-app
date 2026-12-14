import json

from config import ROOT_DIR, TOP_K
from rag import retrieve

EVAL_PATH = ROOT_DIR / "eval" / "eval_set.jsonl"


def load_eval_set() -> list[dict]:
    """Sadece kaynak dosyaları şu an projede MEVCUT olan soruları alır.
    Yeni doküman ekledikçe değerlendirilen soru sayısı kendiliğinden artar."""
    questions = [json.loads(line) for line in EVAL_PATH.open(encoding="utf-8")]
    return [q for q in questions
            if all((ROOT_DIR / f).exists() for f in q["source_files"])]


def first_hit_rank(retrieved_files: list[str], expected: set[str]) -> int | None:
    """Beklenen dosyadan gelen İLK chunk'ın sırası (1'den başlar). Hiç yoksa None."""
    for rank, f in enumerate(retrieved_files, start=1):
        if f in expected:
            return rank
    return None


if __name__ == "__main__":
    questions = load_eval_set()
    answerable = [q for q in questions if q["source_files"]]   # cevapsızlar retrieval'da ölçülmez
    print(f"Değerlendirilen: {len(answerable)} soru (+{len(questions) - len(answerable)} cevapsız, atlandı)\n")

    ranks = []
    for q in answerable:
        chunks = retrieve(q["question"], k=TOP_K)
        retrieved_files = [c["metadata"]["source_file"] for c in chunks]
        rank = first_hit_rank(retrieved_files, set(q["source_files"]))
        ranks.append(rank)
        print(f"{q['id']}  sıra={rank if rank else '✗':<2}  [{q['question_type']}]  {q['question'][:60]}")

    n = len(ranks)
    for k in (1, 3, TOP_K):
        hits = sum(1 for r in ranks if r and r <= k)
        print(f"\nHit@{k}: {hits}/{n} = {hits / n:.0%}", end="")
    mrr = sum(1 / r for r in ranks if r) / n
    print(f"\nMRR  : {mrr:.3f}")