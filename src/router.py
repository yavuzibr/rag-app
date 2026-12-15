"""Soruyu doğru yola yönlendirir: dokümanlar (RAG) mı, destek talepleri tablosu (SQL) mi?

Bilinçli olarak basit, kural tabanlı bir router. Ücretsiz API limitinde her soru için
ekstra bir LLM çağrısı harcamaz, davranışı tahmin edilebilir ve test edilebilir.
Daha fazla veri kaynağı eklendiğinde LLM tabanlı bir router'a geçilebilir.
"""
import re

SQL_SIGNALS = re.compile(r"\b(tickets?|support requests?|csat)\b", re.IGNORECASE)


def route(question: str) -> str:
    return "sql" if SQL_SIGNALS.search(question) else "docs"


if __name__ == "__main__":
    for q in ["How many support tickets in the dataset are about webhooks?",
              "Which ticket category has the lowest average CSAT score?",
              "What is the API rate limit on the Business plan?"]:
        print(f"{route(q):5} <- {q}")
