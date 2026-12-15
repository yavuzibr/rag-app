"""Okapi BM25: klasik anahtar kelime araması.

Embedding araması anlamı yakalar ama nadir ve özel terimleri ("Kubernetes",
"INC-2025-0812", "ai_budget_exceeded") kaçırabilir. BM25 bu kelimeleri birebir eşleştirir.
Dış kütüphane kullanmadan yazıldı; formül kısa ve mülakatta anlatılabilir.
"""
import math
import re
from collections import Counter

TOKEN = re.compile(r"[a-z0-9]+(?:[-_.][a-z0-9]+)*")   # "inc-2025-0812", "ai_budget_exceeded" bölünmez
STOPWORDS = {
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "is", "are", "was", "were",
    "be", "by", "with", "at", "as", "it", "its", "this", "that", "what", "which", "how", "do",
    "does", "did", "can", "i", "we", "you", "my", "our", "their", "from", "if", "when", "after",
}


def tokenize(text: str) -> list[str]:
    return [t for t in TOKEN.findall(text.lower()) if t not in STOPWORDS]


class BM25:
    def __init__(self, documents: list[str], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.docs = [Counter(tokenize(d)) for d in documents]
        self.lengths = [sum(d.values()) for d in self.docs]
        self.avg_len = sum(self.lengths) / len(self.lengths)
        n = len(self.docs)
        df = Counter(term for d in self.docs for term in d)   # kaç dokümanda geçiyor
        # Nadir kelime = yüksek ağırlık. "kubernetes" tek chunk'ta geçer, "quillstack" onlarcasında.
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def scores(self, query: str) -> list[float]:
        terms = tokenize(query)
        result = []
        for doc, length in zip(self.docs, self.lengths):
            s = 0.0
            for t in terms:
                tf = doc.get(t, 0)
                if tf:
                    norm = tf + self.k1 * (1 - self.b + self.b * length / self.avg_len)
                    s += self.idf[t] * tf * (self.k1 + 1) / norm
            result.append(s)
        return result
