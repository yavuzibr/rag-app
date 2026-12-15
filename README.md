# Quillstack RAG — a measured, multi-format RAG system
 
A retrieval-augmented question-answering system over the internal knowledge base of **Quillstack Inc.**, a fictional SaaS company. The company is invented, so an LLM cannot know any of these facts: every correct answer has to come from retrieval.
 
The focus of this project is **measurement, not just a working demo**. Every change was evaluated against a fixed 40-question eval set, and each technique was kept or dropped based on the numbers.
 
| | |
|---|---|
| **Documents** | 26 files: Markdown, PDF, HTML, JSON, CSV |
| **Chunks** | 156 (7 marked as superseded) |
| **Retrieval** (34 questions) | Hit@5 **97%** · Recall@5 **96%** · MRR 0.860 |
| **Answers** (30 judged questions) | Accuracy **88%** · correct citations 28/30 · no hallucination on unanswerable questions (3/3) |
 
## Architecture
 
```mermaid
flowchart LR
    subgraph Indexing["Indexing (once)"]
        D["26 documents<br/>MD · PDF · HTML · JSON"] --> C["chunking.py<br/>convert to Markdown,<br/>split by headings"]
        M["documents_manifest.csv<br/>status, dates"] --> C
        C --> E["bge-m3 embeddings<br/>(local)"]
        E --> V[("Chroma")]
    end
 
    subgraph Query["Query (each question)"]
        Q["Question"] --> R{"router.py"}
        R -- "docs" --> H["Hybrid search<br/>dense + BM25 → RRF"]
        V --> H
        H --> DV["Diversity<br/>max 2 chunks / doc"]
        DV --> L["Gemma 4 31B<br/>+ 2 fallback models"]
        R -- "tickets / CSAT" --> S["Text-to-SQL<br/>read-only SQLite"]
        S --> L
        L --> A["JSON answer<br/>answer · sources · found_in_context"]
    end
```
 
## Dataset
 
A synthetic knowledge base built to contain the problems real company data has:
 
| Folder | Formats | Built-in challenge |
|---|---|---|
| `docs/product/` | MD, HTML, JSON | Archived 2024 pricing next to current pricing, code blocks, HTML navigation noise |
| `docs/policies/` | PDF | Two conflicting versions of the data retention policy, tables inside PDFs |
| `docs/hr/` | PDF, MD | Internal policies in mixed formats |
| `docs/engineering/` | MD | One answer spread across three documents |
| `docs/meetings/` | MD | "Decided but not shipped yet" vs. current behavior |
| `docs/support/` | CSV, JSON | Questions that need counting and averaging, not text search |
 
The eval set (`eval/eval_set.jsonl`) has 40 questions with ground-truth answers and source files, across six types: single-hop, multi-hop, table lookup, temporal conflict, aggregation and unanswerable.
 
## Key decisions and findings
 
Each of these came from an eval result, not from a plan.
 
**1. Multi-format ingestion through one schema.** PDF, HTML and JSON are converted to Markdown first, then all formats go through the same heading-based chunker. Every chunk starts with its section path (`[Webhooks > Signature verification]`), which keeps short chunks searchable.
 
**2. Metadata from a single source of truth.** Adding the engineering docs silently dropped the incident postmortem from search. Its front matter said `status: closed` (the *incident* was closed), and the system read that as *document* status. Nothing crashed; only the eval caught it. Fix: document status now comes from one manifest file for all formats.
 
**3. Superseded documents are filtered, unless the question asks about the past.** An ablation showed that without the filter, the old policy version ranks **first** in search. The LLM still picked the correct version thanks to date labels, so the filter is a second layer of safety, not the only one. Questions like *"What did the Team plan cost in 2024?"* switch the filter off automatically and the model marks the answer as outdated.
 
**4. Diversity + hybrid search, measured separately** (on the 15-document stage, 91 chunks).
 
| Setting | Recall@5 | Multi-hop Q021 | Keyword-heavy Q038 |
|---|---|---|---|
| Dense only | 92% | 33% | not found |
| + max 2 chunks per document | 95% | **100%** | not found |
| + BM25 hybrid (RRF) | **98%** | 67% | found (rank 3) |
 
Diversity fixed a case where one document filled the whole top 5. BM25 (written from scratch, about 40 lines) catches exact terms that embeddings miss, but every technique cost something on at least one question. With all 26 documents, Q038 is missed again: the word "version" in the question matches the release notes.
 
**5. Structured data goes to SQL, not to vector search.** Vector search finds similar text; it cannot count. Questions about support tickets are routed to a text-to-SQL path over a read-only, in-memory SQLite table.
 
## Evaluation
 
Two separate levels, so a failure can be traced to retrieval or to generation:
 
- **Retrieval** (`eval_retrieval.py`, no API calls): Hit@k, MRR and Recall@k at the file level. Superseded files are not counted as required sources.
- **Answers** (`eval_answers.py`): an LLM-as-judge compares each answer with the ground truth (`correct` / `partially_correct` / `incorrect`). Unanswerable questions are scored without the judge: the model must return `found_in_context: false`. Results are written after every question, and `--resume` continues after the free API limit resets.
 
**Answer accuracy by question type** (30 judged questions):
 
| Type | Accuracy |
|---|---|
| Table lookup | 100% |
| Temporal conflict | 100% |
| Single-hop | 91% |
| Multi-hop | 72% |
 
Error analysis showed three failure modes: the model refusing to answer when it had partial information (over-caution), a file-level metric hiding a missing chunk, and one strict judge verdict on a faithful answer. Full details are in [`results.md`](results.md) (experiment log, in Turkish).
 
## Limitations
 
- The answer eval is partial: 33 of 40 questions ran before the free API quota ran out, and 8 of them come from the earlier baseline run.
- Retrieval metrics are file-level. A correct file with the wrong section still counts as a hit.
- The router is rule-based (keywords). It is predictable and free, but it would not scale to many data sources.
- The judge sometimes fell back to a model from the same family as the answer model, which can bias scores.
 
## Run it
 
```bash
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
 
# .env
OPENROUTER_API_KEY=your_key
 
python src/indexing.py            # chunk + embed + store (first run downloads bge-m3, ~2 GB)
python src/rag.py                 # ask four sample questions
python src/eval_retrieval.py      # retrieval metrics (no API calls)
python src/eval_answers.py        # answer eval (~80 requests; use --resume across days)
```
 
Ablations and debugging:
 
```bash
python src/eval_retrieval.py dense nodiv   # dense only, no diversity
python src/debug_query.py Q021             # top 10 results with dense and BM25 ranks
python src/ablation_status_filter.py       # answers with the status filter on and off
```
 
## Project structure
 
```
src/
├── config.py                 all settings in one place
├── chunking.py               MD / PDF / HTML / JSON → Markdown → chunks
├── indexing.py               bge-m3 embeddings → Chroma
├── bm25.py                   keyword search (no external library)
├── retrieval.py              dense + BM25 → RRF → diversity
├── router.py                 docs or SQL
├── sql_tool.py               CSV → read-only SQLite, text-to-SQL
├── llm.py                    OpenRouter client, retries, model fallback
├── rag.py                    end-to-end question answering
├── eval_retrieval.py         Hit@k, MRR, Recall@k
├── eval_answers.py           LLM-as-judge, resumable
├── debug_query.py            inspect one question's ranking
└── ablation_status_filter.py status filter on/off
docs/                         the knowledge base
metadata/documents_manifest.csv
eval/eval_set.jsonl           40 questions with ground truth
results.md                    experiment log
```
 
## Tech stack
 
Python · Chroma (embedded) · `BAAI/bge-m3` via sentence-transformers · OpenRouter (Gemma 4 31B for answers, Nemotron 3 Ultra as judge) · pypdf · SQLite. No RAG framework: every step is plain Python, so each component can be read, tested and explained.
 
## Next steps
 
- Raise top-k for multi-hop questions and measure the trade-off
- Prompt rule for partial answers ("give what you found, state what is missing")
- Chunk-level eval labels, so section-level misses become visible
- Accept alternative sources (like the FAQ) in the eval set
- Compare all four LLMs and both embedding models on the same eval set
