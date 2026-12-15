"""Cevap kalitesi eval'i (LLM-as-judge).

Kullanım:
    python src/eval_answers.py            yeni bir çalıştırma başlatır
    python src/eval_answers.py --resume   son çalıştırmanın kaldığı yerden devam eder

Her soru bitince sonuç dosyaya yazılır. Günlük API limiti dolarsa ilerleme kaybolmaz:
limit sıfırlanınca --resume ile devam edilir.
"""
import json
import sys
import time
from datetime import datetime

from config import ROOT_DIR, LLM_MODELS
from llm import call_with_fallback
from rag import answer
from eval_retrieval import load_eval_set

RESULTS_DIR = ROOT_DIR / "eval" / "results"
JUDGE_MODELS = [LLM_MODELS["judge"], LLM_MODELS["fallback_1"]]
PAUSE_SECONDS = 3   # ücretsiz limit: dakikada 20 istek -> istekler arası ~3 sn

JUDGE_PROMPT = """You grade the answer of a RAG system against a reference answer.
Judge ONLY factual agreement with the reference. Ignore style, length and extra wording.
- "correct": all key facts of the reference are present and nothing contradicts it
- "partially_correct": some key facts are missing, but nothing stated is wrong
- "incorrect": a key fact is wrong, contradicts the reference, or the answer is missing
Respond with ONLY a JSON object:
{"verdict": "correct" | "partially_correct" | "incorrect", "reason": "<one short sentence>"}"""

SCORES = {"correct": 1.0, "partially_correct": 0.5, "incorrect": 0.0}


def validate_verdict(data: dict):
    if data.get("verdict") not in SCORES:
        raise ValueError(f"Geçersiz verdict: {data.get('verdict')!r}")


def judge(question: str, reference: str, candidate: str) -> dict:
    messages = [
        {"role": "system", "content": JUDGE_PROMPT},
        {"role": "user", "content": f"Question: {question}\n\nReference answer: {reference}\n\n"
                                    f"Candidate answer: {candidate}"},
    ]
    data, model = call_with_fallback(JUDGE_MODELS, messages, validate_verdict)
    data["judge_model"] = model
    return data


def evaluate_one(q: dict) -> dict:
    result = answer(q["question"])
    row = {"id": q["id"], "type": q["question_type"], "question": q["question"],
           "expected": q["ground_truth"], "answer": result["answer"], "route": result["route"],
           "found_in_context": result["found_in_context"], "model": result["model"],
           "cited_files": result["source_files"], "expected_files": q["source_files"]}

    if q["question_type"] == "unanswerable":
        # Cevapsız soru: judge'a gerek yok, model "bilmiyorum" demeli
        row["score"] = 1.0 if result["found_in_context"] is False else 0.0
        row["verdict"] = "correct_abstain" if row["score"] else "HALLUCINATED"
    else:
        time.sleep(PAUSE_SECONDS)
        verdict = judge(q["question"], q["ground_truth"], result["answer"])
        row.update(verdict=verdict["verdict"], reason=verdict["reason"],
                   judge_model=verdict["judge_model"], score=SCORES[verdict["verdict"]],
                   cited_correct_file=bool(set(q["source_files"]) & set(result["source_files"])))
    return row


def results_file(resume: bool):
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    existing = sorted(RESULTS_DIR.glob("answers_*.jsonl"))
    if resume and existing:
        return existing[-1]
    return RESULTS_DIR / f"answers_{datetime.now():%Y%m%d_%H%M}.jsonl"


def summarize(rows: list[dict]):
    answerable = [r for r in rows if r["type"] != "unanswerable"]
    unanswerable = [r for r in rows if r["type"] == "unanswerable"]
    print(f"\n=== Özet ({len(rows)} soru) ===")
    if answerable:
        print(f"Doğruluk (cevaplanabilir) : {sum(r['score'] for r in answerable) / len(answerable):.0%}")
        print(f"Doğru kaynak gösterme     : {sum(r['cited_correct_file'] for r in answerable)}/{len(answerable)}")
    if unanswerable:
        print(f"Doğru 'bilmiyorum'        : {sum(r['score'] for r in unanswerable):.0f}/{len(unanswerable)}")

    print("\nSoru tipine göre doğruluk:")
    for t in sorted({r["type"] for r in answerable}):
        group = [r for r in answerable if r["type"] == t]
        print(f"  {t:18} {sum(r['score'] for r in group) / len(group):>5.0%}  ({len(group)} soru)")

    judges = sorted({r.get("judge_model") for r in answerable if r.get("judge_model")})
    print(f"\nJudge model(ler)i: {judges}")


if __name__ == "__main__":
    resume = "--resume" in sys.argv
    out = results_file(resume)
    done = {}
    if out.exists():
        done = {json.loads(l)["id"]: json.loads(l) for l in out.open(encoding="utf-8")}

    questions = load_eval_set()
    todo = [q for q in questions if q["id"] not in done]
    print(f"Dosya: {out.relative_to(ROOT_DIR)}")
    print(f"{len(questions)} sorudan {len(done)} tanesi hazır, {len(todo)} tanesi çalışacak "
          f"(soru başına ~2 istek, ücretsiz limit günde 50)\n")

    with out.open("a", encoding="utf-8") as f:
        for q in todo:
            try:
                row = evaluate_one(q)
            except RuntimeError as e:
                print(f"\n{q['id']} çalıştırılamadı, durduruluyor. Günlük limit dolmuş olabilir.\n{e}")
                print("Limit sıfırlanınca kaldığın yerden devam et:  python src/eval_answers.py --resume")
                break
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()                                   # her soru anında diske yazılır
            done[q["id"]] = row
            print(f"{row['id']}  {row['verdict']:<18} [{row['type']}]  {row['question'][:55]}")
            time.sleep(PAUSE_SECONDS)

    summarize(list(done.values()))
    print(f"\nDetaylar: {out.relative_to(ROOT_DIR)}")
