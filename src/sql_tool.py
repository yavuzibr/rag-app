"""Yapılandırılmış veri yolu: support_tickets.csv -> SQLite -> LLM'in yazdığı SQL.

Vektör araması "benzer metni" bulur ama sayamaz, ortalama alamaz.
"Kaç webhook ticket'ı var?" gibi sorular burada SQL ile cevaplanır.
"""
import csv
import re
import sqlite3
from functools import lru_cache

from config import LLM_MODELS, TICKETS_CSV, ROOT_DIR
from llm import call_with_fallback

TABLE = "tickets"
INT_COLUMNS = {"csat_score"}
CATEGORICAL = ["customer_plan", "region", "category", "priority", "status"]
SOURCE_FILE = TICKETS_CSV.relative_to(ROOT_DIR).as_posix()
MODELS = [LLM_MODELS["primary"], LLM_MODELS["fallback_1"], LLM_MODELS["fallback_2"]]


@lru_cache(maxsize=1)
def get_connection() -> sqlite3.Connection:
    """CSV'yi bellekteki bir SQLite tablosuna yükler. Veritabanı sadece okunabilir."""
    with TICKETS_CSV.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    columns = list(rows[0].keys())

    conn = sqlite3.connect(":memory:", check_same_thread=False)
    col_defs = ", ".join(f"{c} {'INTEGER' if c in INT_COLUMNS else 'TEXT'}" for c in columns)
    conn.execute(f"CREATE TABLE {TABLE} ({col_defs})")
    conn.executemany(f"INSERT INTO {TABLE} VALUES ({', '.join('?' * len(columns))})",
                     [[int(r[c]) if c in INT_COLUMNS else r[c] for c in columns] for r in rows])
    conn.execute("PRAGMA query_only = ON")   # LLM'in yazdığı SQL hiçbir şeyi değiştiremez
    return conn


@lru_cache(maxsize=1)
def schema_description() -> str:
    """LLM'e tabloyu tanıtan metin: sütunlar + kategorik sütunların olası değerleri."""
    conn = get_connection()
    cols = [r[1] + " " + r[2] for r in conn.execute(f"PRAGMA table_info({TABLE})")]
    lines = [f"Table {TABLE}({', '.join(cols)})", "One row = one customer support ticket.",
             "Possible values:"]
    for c in CATEGORICAL:
        values = [r[0] for r in conn.execute(f"SELECT DISTINCT {c} FROM {TABLE} ORDER BY 1")]
        lines.append(f"- {c}: {', '.join(values)}")
    lines.append("- csat_score: integer 1-5 (customer satisfaction)")
    lines.append("- created_at: ISO 8601 text, e.g. 2025-08-12T09:40:00Z")
    return "\n".join(lines)


SAFE_SQL = re.compile(r"^\s*(select|with)\b", re.IGNORECASE)


def run_sql(sql: str, max_rows: int = 50) -> tuple[list[str], list[tuple]]:
    sql = sql.strip().rstrip(";")
    if not SAFE_SQL.match(sql) or ";" in sql:
        raise ValueError(f"Sadece tek bir SELECT sorgusuna izin var: {sql!r}")
    cursor = get_connection().execute(sql)
    return [d[0] for d in cursor.description], cursor.fetchmany(max_rows)


SQL_PROMPT = """You translate a question into ONE SQLite SELECT query over this table:

{schema}

Rules:
- Use only the table and columns above. Use exact category values as listed.
- When the question asks "what/why", also select the text columns (subject, resolution) that explain it.
- Respond with ONLY a JSON object: {{"sql": "<query>"}}"""

ANSWER_PROMPT = """You are the internal knowledge assistant of Quillstack Inc.
Answer the question using ONLY the SQL result below. Do not invent numbers.
Respond with ONLY a JSON object:
{"answer": "<answer>", "found_in_context": true}
If the result does not answer the question, set "found_in_context" to false."""


def _require(*keys):
    def check(data):
        missing = set(keys) - data.keys()
        if missing:
            raise ValueError(f"Eksik alanlar: {missing}")
    return check


def answer_with_sql(question: str) -> dict:
    # 1) Soru -> SQL
    sql_data, _ = call_with_fallback(MODELS, [
        {"role": "system", "content": SQL_PROMPT.format(schema=schema_description())},
        {"role": "user", "content": question},
    ], _require("sql"))
    columns, rows = run_sql(sql_data["sql"])

    # 2) SQL sonucu -> cevap
    table = "\n".join([" | ".join(columns)] + [" | ".join(map(str, r)) for r in rows])
    data, model = call_with_fallback(MODELS, [
        {"role": "system", "content": ANSWER_PROMPT},
        {"role": "user", "content": f"SQL: {sql_data['sql']}\n\nResult:\n{table}\n\nQuestion: {question}"},
    ], _require("answer", "found_in_context"))

    data.update(model=model, route="sql", sql=sql_data["sql"], sources=[SOURCE_FILE],
                source_files=[SOURCE_FILE], retrieved=[])
    return data


if __name__ == "__main__":
    print(schema_description())
    print()
    for sql in ["SELECT COUNT(*) FROM tickets WHERE category = 'webhooks'",
                "SELECT category, ROUND(AVG(csat_score), 2) AS avg_csat FROM tickets "
                "GROUP BY category ORDER BY avg_csat LIMIT 3"]:
        print(sql, "->", run_sql(sql))
