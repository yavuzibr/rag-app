"""OpenRouter istemcisi: tekrar deneme ve JSON ayrıştırma. Cevap, SQL ve judge hepsi bunu kullanır."""
import json
import re
import time

import openai
from openai import OpenAI

from config import OPENROUTER_API_KEY, OPENROUTER_BASE_URL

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


def parse_json(raw: str) -> dict:
    """Genel JSON ayrıştırıcı: hem cevaplar hem judge için kullanılır."""
    # Bazı modeller JSON'u ```json ... ``` içine sarar; önce onu temizle
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip())
    return json.loads(cleaned)


def call_with_fallback(models: list[str], messages: list[dict], validate) -> tuple[dict, str]:
    """Modelleri sırayla dener. validate(data) geçersizse ValueError fırlatmalı.
    Döner: (data, kullanılan_model)"""
    errors = []
    for model in models:
        try:
            data = parse_json(call_llm(model, messages))
            validate(data)
            return data, model
        except Exception as e:   # rate limit, model kalkmış, bozuk JSON...
            errors.append(f"{model}: {type(e).__name__}: {e}")
    raise RuntimeError("Hiçbir model cevap veremedi:\n" + "\n".join(errors))
