"""Uçtan uca soru-cevap: router -> (dokümanlar: retrieval + LLM) veya (tablo: SQL + LLM)."""
from config import LLM_MODELS
from llm import call_with_fallback
from retrieval import retrieve
from router import route
from sql_tool import answer_with_sql

# Sırayla denenecek modeller: biri hata verirse sonrakine geçilir
ANSWER_MODELS = [LLM_MODELS["primary"], LLM_MODELS["fallback_1"], LLM_MODELS["fallback_2"]]

SYSTEM_PROMPT = """You are the internal knowledge assistant of Quillstack Inc.
Rules:
1. Answer ONLY with information from the provided context. Never use outside knowledge.
2. If the context does not contain the answer, set "found_in_context" to false and say you don't know.
3. Cite the chunk ids you used in "sources".
4. Chunks marked status="superseded" are outdated versions. Use them only if the question asks
   about the past, and say that the information is outdated.
5. Respond with ONLY a JSON object, no other text:
{"answer": "<answer>", "sources": ["<chunk_id>", ...], "found_in_context": true}"""

REQUIRED_ANSWER_FIELDS = {"answer", "sources", "found_in_context"}


def build_context(chunks: list[dict]) -> str:
    return "\n\n".join(
        f'<chunk id="{c["chunk_id"]}" source="{c["metadata"]["source_file"]}" '
        f'updated="{c["metadata"]["last_updated"]}" status="{c["metadata"]["status"]}">\n'
        f'{c["text"]}\n</chunk>'
        for c in chunks
    )


def validate_answer(data: dict):
    if not REQUIRED_ANSWER_FIELDS <= data.keys():
        raise ValueError(f"Eksik alanlar: {set(data.keys())}")


def generate(question: str, chunks: list[dict]) -> dict:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Context:\n{build_context(chunks)}\n\nQuestion: {question}"},
    ]
    data, model = call_with_fallback(ANSWER_MODELS, messages, validate_answer)
    data["model"] = model
    return data


def answer(question: str, only_current: bool | None = None) -> dict:
    if route(question) == "sql":
        return answer_with_sql(question)

    chunks = retrieve(question, only_current=only_current)
    result = generate(question, chunks)
    # chunk id'lerini dosya adlarına çevir (eval'de source_files ile karşılaştırmak için)
    id_to_file = {c["chunk_id"]: c["metadata"]["source_file"] for c in chunks}
    result["source_files"] = sorted({id_to_file[s] for s in result["sources"] if s in id_to_file})
    result["retrieved"] = [c["chunk_id"] for c in chunks]
    result["route"] = "docs"
    return result


if __name__ == "__main__":
    questions = [
        "What is the API rate limit on the Business plan?",                    # tablo
        "What did the Team plan cost in 2024?",                               # geçmiş -> arşiv dahil
        "How many support tickets in the dataset are about webhooks?",        # SQL yolu
        "Who is the CEO of Quillstack?",                                      # cevapsız
    ]
    for q in questions:
        r = answer(q)
        print(f"\nSoru    : {q}")
        print(f"Yol     : {r['route']}" + (f"   SQL: {r['sql']}" if r["route"] == "sql" else ""))
        print(f"Cevap   : {r['answer']}")
        print(f"Bulundu : {r['found_in_context']}")
        print(f"Kaynak  : {r['source_files']}")
        print(f"Model   : {r['model']}")
