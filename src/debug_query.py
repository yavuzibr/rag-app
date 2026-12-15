import sys

from config import RETRIEVAL_MODE, MAX_CHUNKS_PER_DOC
from retrieval import retrieve
from eval_retrieval import load_eval_set, required_sources

# Kullanım: python src/debug_query.py Q021 [dense] [nodiv]
qid = sys.argv[1] if len(sys.argv) > 1 else "Q021"
mode = "dense" if "dense" in sys.argv else RETRIEVAL_MODE
max_per_doc = None if "nodiv" in sys.argv else MAX_CHUNKS_PER_DOC

q = next(q for q in load_eval_set() if q["id"] == qid)
expected = required_sources(q)

print(f"{qid}: {q['question']}")
print(f"Beklenen: {sorted(expected)}")
print(f"Ayarlar : mode={mode}, max_per_doc={max_per_doc}\n")

for rank, c in enumerate(retrieve(q["question"], k=10, mode=mode, max_per_doc=max_per_doc), start=1):
    mark = "✓" if c["metadata"]["source_file"] in expected else " "
    # hybrid: RRF skoru + her listedeki sırası; dense: mesafe
    info = (f"rrf={c['score']:.4f} {c['ranks']}" if "score" in c else f"mesafe={c['distance']:.3f}")
    print(f"{rank:2}. {mark} {c['chunk_id']:28} {c['metadata']['section'][:45]:45}  {info}")