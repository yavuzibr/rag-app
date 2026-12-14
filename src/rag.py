import json
import re
import time

import openai
from openai import OpenAI

from config import OPENROUTER_API_KEY, OPENROUTER_BASE_URL, LLM_MODELS, TOP_K
from indexing import embed, get_collection

client = OpenAI(api_key=OPENROUTER_API_KEY, base_url=OPENROUTER_BASE_URL)

TRANSIENT_ERRORS = (openai.InternalServerError, openai.RateLimitError, openai.APIConnectionError)


def call_llm(model: str, messages: list[dict], retries: int = 2) -> str:
    """Geçici hatalarda (503, 429, bağlantı) bekleyip tekrar dener.
    Kalıcı hatalarda (ör. yanlış model ID) hemen hata fırlatır."""
    for attempt in range(retries + 1):
        try:
            response = client.chat.completions.create(model=model, messages=messages, temperature=0)
            return response.choices[0].message.content or ""
        except TRANSIENT_ERRORS:
            if attempt == retries:
                raise
            time.sleep(5 * (attempt + 1))   # 5 sn, sonra 10 sn bekle


# Sırayla denenecek modeller: biri hata verirse sonrakine geçilir
ANSWER_MODELS = [LLM_MODELS["primary"], LLM_MODELS["fallback_1"], LLM_MODELS["fallback_2"]]

SYSTEM_PROMPT = """You are the internal knowledge assistant of Quillstack Inc.
Rules:
1. Answer ONLY with information from the provided context. Never use outside knowledge.
2. If the context does not contain the answer, set "found_in_context" to false and say you don't know.
3. Cite the chunk ids you used in "sources".
4. Respond with ONLY a JSON object, no other text:
{"answer": "<answer>", "sources": ["<chunk_id>", ...], "found_in_context": true}"""


# ---------- 1. Retrieval ----------
def retrieve(question: str, k: int = TOP_K, only_current: bool = True) -> list[dict]:
    result = get_collection().query(
        query_embeddings=embed([question]),
        n_results=k,
        where={"status": "current"} if only_current else None,   # False = ablation için filtresiz
    )
    return [
        {"chunk_id": cid, "text": doc, "metadata": meta, "distance": dist}
        for cid, doc, meta, dist in zip(result["ids"][0], result["documents"][0],
                                        result["metadatas"][0], result["distances"][0])
    ]

# ---------- 2. Prompt ----------
def build_context(chunks: list[dict]) -> str:
    return "\n\n".join(
        f'<chunk id="{c["chunk_id"]}" source="{c["metadata"]["source_file"]}" '
        f'updated="{c["metadata"]["last_updated"]}">\n{c["text"]}\n</chunk>'
        for c in chunks
    )


def parse_json(raw: str) -> dict:
    """Genel JSON ayrıştırıcı: hem cevaplar hem judge için kullanılır."""
    # Bazı modeller JSON'u ```json ... ``` içine sarar; önce onu temizle
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip())
    return json.loads(cleaned)


REQUIRED_ANSWER_FIELDS = {"answer", "sources", "found_in_context"}


# ---------- 3. Generation ----------
def generate(question: str, chunks: list[dict]) -> dict:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Context:\n{build_context(chunks)}\n\nQuestion: {question}"},
    ]
    errors = []
    for model in ANSWER_MODELS:
        try:
            raw = call_llm(model, messages)
            data = parse_json(raw)
            if not REQUIRED_ANSWER_FIELDS <= data.keys():
                raise ValueError(f"Eksik alanlar: {set(data.keys())}")
            data["model"] = model
            return data
        except Exception as e:   # rate limit, model kalkmış, bozuk JSON...
            errors.append(f"{model}: {type(e).__name__}: {e}")
    raise RuntimeError("Hiçbir model cevap veremedi:\n" + "\n".join(errors))


# ---------- Hepsi bir arada ----------
def answer(question: str, only_current: bool = True) -> dict:
    chunks = retrieve(question, only_current=only_current)
    result = generate(question, chunks)
    # chunk id'lerini dosya adlarına çevir (eval'de source_files ile karşılaştırmak için)
    id_to_file = {c["chunk_id"]: c["metadata"]["source_file"] for c in chunks}
    result["source_files"] = sorted({id_to_file[s] for s in result["sources"] if s in id_to_file})
    result["retrieved"] = [c["chunk_id"] for c in chunks]
    return result


if __name__ == "__main__":
    questions = [
        "What is the API rate limit on the Business plan?",                       # tablo
        "A Business workspace used 370,000 task runs in one month. How much overage does it pay?",  # hesap
        "Who is the CEO of Quillstack?",                                         # cevapsız
    ]
    for q in questions:
        r = answer(q)
        print(f"\nSoru    : {q}")
        print(f"Cevap   : {r['answer']}")
        print(f"Bulundu : {r['found_in_context']}")
        print(f"Kaynak  : {r['source_files']}  {r['sources']}")
        print(f"Model   : {r['model']}")