import json
import time
from datetime import datetime

from config import ROOT_DIR, LLM_MODELS
from rag import answer, client, parse_json
from eval_retrieval import load_eval_set
from rag import answer, call_llm, parse_json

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


def judge(question: str, reference: str, candidate: str) -> dict:
    messages = [
        {"role": "system", "content": JUDGE_PROMPT},
        {"role": "user", "content": f"Question: {question}\n\nReference answer: {reference}\n\n"
                                    f"Candidate answer: {candidate}"},
    ]
    errors = []
    for model in JUDGE_MODELS:
        try:
            data = parse_json(call_llm(model, messages))
            if data.get("verdict") in SCORES:
                data["judge_model"] = model
                return data
            errors.append(f"{model}: geçersiz verdict {data.get('verdict')!r}")
        except Exception as e:
            errors.append(f"{model}: {type(e).__name__}: {e}")
    raise RuntimeError("Judge çalışmadı:\n" + "\n".join(errors))

def evaluate_one(q: dict) -> dict:
    result = answer(q["question"])
    row = {"id": q["id"], "type": q["question_type"], "question": q["question"],
           "expected": q["ground_truth"], "answer": result["answer"],
           "found_in_context": result["found_in_context"], "model": result["model"],
           "cited_files": result["source_files"], "expected_files": q["source_files"]}

    if not q["source_files"]:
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


if __name__ == "__main__":
    questions = load_eval_set()
    print(f"{len(questions)} soru değerlendirilecek "
          f"(yaklaşık {2 * len(questions)} istek, ücretsiz limit günde 50)\n")

    rows = []
    for q in questions:
        row = evaluate_one(q)
        rows.append(row)
        print(f"{row['id']}  {row['verdict']:<18} [{row['type']}]  {row['question'][:55]}")
        time.sleep(PAUSE_SECONDS)

    # Sonuçları dosyaya kaydet: hangi cevap neden yanlış, sonradan incelenebilsin
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out = RESULTS_DIR / f"answers_{datetime.now():%Y%m%d_%H%M}.jsonl"
    with out.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    answerable = [r for r in rows if r["expected_files"]]
    unanswerable = [r for r in rows if not r["expected_files"]]
    print(f"\nDoğruluk (cevaplanabilir) : {sum(r['score'] for r in answerable) / len(answerable):.0%}")
    print(f"Doğru kaynak gösterme     : {sum(r['cited_correct_file'] for r in answerable)}/{len(answerable)}")
    if unanswerable:
        print(f"Doğru 'bilmiyorum'        : {sum(r['score'] for r in unanswerable):.0f}/{len(unanswerable)}")
    print(f"\nDetaylar: {out.relative_to(ROOT_DIR)}")