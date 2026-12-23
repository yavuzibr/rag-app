# Quillstack RAG
### An Evaluation-Driven, Multi-Format Retrieval-Augmented Generation System

Quillstack RAG is a Python-based question-answering system that allows users to retrieve information and ask questions about a company's internal knowledge base.

It combines semantic search, keyword search, document filtering, and structured SQL queries to provide answers grounded in available data.

**The main goal of this project is not simply to build a chatbot, but to understand, measure, and improve how reliably an AI system retrieves information and generates answers.**

Rather than assuming that a more complex system is always better, different retrieval strategies were tested against a fixed evaluation dataset. Each major technical decision was kept, changed, or discarded based on experimental results.

---

## 1. The Problem

Imagine asking an AI assistant questions about a company's internal documentation:

- What is the current pricing of the Team plan?
- What was the pricing policy in 2024?
- How does webhook signature verification work?
- What is the company's data retention policy?
- How many support tickets were received last month?

A general-purpose LLM cannot reliably answer these questions because the information belongs to a private company knowledge base that it has never seen.

Even when documents are provided, several challenges remain:

- Information is spread across different files and formats.
- Old and current versions of documents may conflict.
- A single question may require information from multiple documents.
- Some questions require exact keyword matching rather than semantic similarity.
- Numerical questions require counting or aggregation, not document retrieval.
- The model may generate unsupported information when the required answer is unavailable.

Quillstack RAG was built to explore and address these challenges.

## 2. What Is Quillstack?

Quillstack Inc. is a fictional SaaS company created specifically for this project.

Its synthetic knowledge base contains realistic company information, including product documentation, pricing policies, HR policies, engineering documentation, meeting notes, and customer support records.

The company is fictional by design. This means the LLM cannot rely on general knowledge to answer company-specific questions. Correct answers must come from the provided knowledge base.

### Dataset Overview

| Category | Content | Formats |
|---|---|---|
| Product | Product features, pricing, documentation | Markdown, HTML, JSON |
| Policies | Company policies and historical versions | PDF |
| HR | Internal HR documentation | PDF, Markdown |
| Engineering | Technical documentation and implementation details | Markdown |
| Meetings | Decisions and planned features | Markdown |
| Support | Customer support records and satisfaction data | CSV, JSON |

**Dataset statistics:**

- 26 source documents
- 156 text chunks
- 7 chunks marked as superseded
- 5 supported document formats
- 40 evaluation questions

The dataset deliberately includes realistic information retrieval challenges:

- Historical and current pricing information
- Conflicting versions of company policies
- Tables embedded in PDF documents
- HTML navigation noise
- Information distributed across multiple documents
- Features that were discussed but never shipped
- Structured support data requiring numerical calculations

---

## 3. How Does the System Work?

The system has two main stages: document indexing and question answering.

### 3.1 Document Indexing

Before users can ask questions, the documents must be processed and indexed.

In simple terms, indexing converts documents into searchable representations that the system can retrieve later.

The indexing pipeline works as follows:

1. **Document ingestion:** Read Markdown, PDF, HTML, and JSON files.
2. **Format normalization:** Convert supported formats into a common Markdown representation.
3. **Chunking:** Split documents into smaller, meaningful sections.
4. **Metadata enrichment:** Attach document information, section paths, and version status.
5. **Embedding generation:** Convert text chunks into numerical vectors using BGE-M3.
6. **Vector storage:** Store the vectors and their metadata in Chroma.

A document is divided into smaller pieces because retrieving an entire document for every question is inefficient and often introduces irrelevant information.

Each chunk also preserves its section path, helping the retrieval system understand where the information originally appeared.

### Indexing Pipeline

```mermaid
flowchart TD
    A["Source Documents<br/>MD · PDF · HTML · JSON"] --> B["Document Processing"]
    B --> C["Markdown Normalization"]
    C --> D["Heading-Aware Chunking"]
    E["Document Manifest<br/>Status · Dates · Metadata"] --> D
    D --> F["BGE-M3 Embeddings"]
    F --> G[("Chroma Vector Database")]
```

### 3.2 Question Answering

When a user submits a question, the system first determines what kind of information is needed.

It then selects the appropriate retrieval strategy.

There are two main paths:

**Path A: Document-based questions**

For questions about company policies, product documentation, engineering information, and similar content, the system uses hybrid retrieval.

**Path B: Structured data questions**

For questions requiring counting, averaging, or querying support records, the system uses SQL instead of vector search.

This distinction is important because semantic search is good at finding relevant text, but it is not designed to reliably calculate numerical results.

### Query Processing Pipeline

```mermaid
flowchart TD
    A["User Question"] --> B["Question Router"]

    B -->|Document Question| C["Hybrid Retrieval"]
    B -->|Structured Data Question| D["Text-to-SQL"]

    C --> E["Context Selection"]
    D --> F["Read-Only SQLite"]

    E --> G["LLM"]
    F --> G

    G --> H["Structured JSON Response"]
    H --> I["Answer + Sources + Context Status"]
```

---

## 4. Retrieval Strategy

Retrieval is one of the most important parts of a RAG system.

The quality of the final answer depends heavily on whether the system retrieves the right information in the first place.

Quillstack combines two retrieval approaches.

### 4.1 Dense Retrieval (Semantic Search)

Dense retrieval converts questions and document chunks into numerical vectors using the BGE-M3 embedding model.

The system compares these vectors to find semantically similar content.

For example:

A user asks:

"How can I verify that an incoming webhook request is authentic?"

The system may retrieve a document section about webhook signature verification, even if the exact wording is different.

This is useful when users express the same concept using different words.

### 4.2 BM25 (Keyword Search)

Semantic search does not always perform well with exact identifiers, version numbers, technical terms, and unusual keywords.

BM25 addresses this by ranking documents based on keyword matches.

For example:

A question containing a specific release identifier or technical code may be difficult to retrieve through semantic similarity alone.

BM25 helps capture these exact matches.

The BM25 implementation in this project was written from scratch without an external search library.

### 4.3 Hybrid Search with Reciprocal Rank Fusion

Instead of relying on only one retrieval method, Quillstack combines dense and BM25 results using Reciprocal Rank Fusion (RRF).

RRF combines rankings from different retrieval systems into a unified ranking.

The system also applies a document diversity constraint, allowing a maximum of two chunks from the same document in the selected results.

This prevents one document from occupying the entire context window.

### Retrieval Flow

```mermaid
flowchart TD
    A["User Question"] --> B["Dense Retrieval"]
    A --> C["BM25 Keyword Search"]

    B --> D["Reciprocal Rank Fusion"]
    C --> D

    D --> E["Document Diversity"]
    E --> F["Selected Context"]
    F --> G["LLM"]
```

---

## 5. Temporal Document Handling

One of the challenges addressed by this project is retrieving the correct document version.

For example, the knowledge base contains both historical and current pricing information.

If a user asks:

"What is the current Team plan price?"

The system should prioritize the current document rather than an archived version.

However, if the user asks:

"What was the Team plan price in 2024?"

Historical information must become searchable.

To handle this, documents have version and status metadata maintained through a central manifest file.

The system uses this metadata to filter superseded documents by default.

Historical documents can be included when the question explicitly refers to the past.

This approach helps reduce outdated information being retrieved as current information.

---

## 6. Structured Data: Why SQL Instead of RAG?

Not every question should be answered through vector search.

Consider the following question:

"How many support tickets were received?"

A vector database can retrieve documents related to support tickets, but it cannot reliably calculate the exact number of records.

For this reason, support data is processed through a separate Text-to-SQL pipeline.

The process is:

1. The question router identifies a structured data query.
2. The question is converted into a SQL query.
3. The query runs against a read-only, in-memory SQLite database.
4. The resulting data is passed to the LLM.
5. The LLM generates a natural-language answer.

This allows the application to handle both unstructured documents and structured datasets.

---

## 7. LLM Integration and Answer Generation

After retrieving relevant information, the system sends the selected context to the language model.

The LLM is responsible for generating a structured response based on the available evidence.

The response contains three main fields:

| Field | Description |
|---|---|
| `answer` | The generated answer |
| `sources` | The sources used to support the answer |
| `found_in_context` | Whether sufficient information was found in the retrieved context |

The application uses OpenRouter for LLM access.

Gemma 4 31B is used as the primary answer model, with two fallback models configured for alternative execution when needed.

The response is expected to follow a JSON structure, making it easier for the application to process the answer and its sources.

The system also handles questions that cannot be answered from the available documents.

Instead of inventing information, it should indicate that the required information was not found.

---

## 8. Evaluation: Measuring Instead of Guessing

A working RAG application does not necessarily mean that it retrieves accurate information or generates reliable answers.

For this reason, Quillstack includes a dedicated evaluation pipeline.

The evaluation dataset contains 40 questions with ground-truth answers and expected source files.

It covers six question types:

| Question Type | Description |
|---|---|
| Single-hop | Answerable from one document or information source |
| Multi-hop | Requires combining information from multiple sources |
| Table lookup | Requires retrieving information from tables |
| Temporal conflict | Requires distinguishing historical and current information |
| Aggregation | Requires counting or calculating structured data |
| Unanswerable | Cannot be answered from the available knowledge base |

Evaluation is divided into two separate stages.

### 8.1 Retrieval Evaluation

Retrieval evaluation measures whether the system finds the expected source documents.

The following metrics are used:

- **Hit@K:** Whether at least one relevant source appears in the top K results.
- **Recall@K:** How many of the expected relevant sources are retrieved within the top K.
- **MRR (Mean Reciprocal Rank):** How highly the first relevant result appears in the ranking.

Retrieval evaluation does not require LLM API calls.

### 8.2 Answer Evaluation

Answer evaluation measures whether the generated answer matches the expected answer.

An LLM-as-a-Judge approach is used to classify answers as:

- Correct
- Partially correct
- Incorrect

Unanswerable questions are evaluated separately. The model must correctly indicate that the answer was not found in the context.

The evaluation process saves results after each question and supports resuming interrupted runs using `--resume`.

### 8.3 Current Evaluation Results

The following results are from the experiments documented in this repository.

**Retrieval performance**

| Metric | Result |
|---|---:|
| Hit@5 | 97% |
| Recall@5 | 96% |
| MRR | 0.860 |

Retrieval metrics were calculated using 34 evaluated questions and operate at the file level.

**Answer performance**

| Metric | Result |
|---|---:|
| Answer Accuracy | 88% |
| Correct Citations | 28/30 |
| Unanswerable Questions | 3/3 correctly handled |

Answer accuracy is based on 30 judged questions.

**Accuracy by question type**

| Question Type | Accuracy |
|---|---:|
| Table lookup | 100% |
| Temporal conflict | 100% |
| Single-hop | 91% |
| Multi-hop | 72% |

These results are experimental observations, not a guarantee of performance on arbitrary real-world datasets.

The answer evaluation is partial rather than a complete, independently repeated evaluation of all 40 questions. Some results come from an earlier baseline run.

---

## 9. Experiments and Engineering Decisions

A central part of this project was comparing different retrieval configurations instead of assuming that additional techniques would always improve performance.

The following experiment was performed on an earlier 15-document dataset containing 91 chunks.

### Retrieval Ablation Study

| Configuration | Recall@5 | Multi-hop Q021 | Keyword-heavy Q038 |
|---|---:|---:|---|
| Dense only | 92% | 33% | Not found |
| Dense + Diversity | 95% | 100% | Not found |
| Hybrid + Diversity | 98% | 67% | Found (rank 3) |

Several observations emerged:

**1. Document diversity improved retrieval coverage.**

Without diversity constraints, one document could occupy most of the top results.

Limiting the number of chunks per document helped retrieve information from different sources.

**2. BM25 improved exact keyword retrieval.**

Hybrid search successfully retrieved a keyword-heavy query that dense retrieval missed.

However, combining retrieval strategies did not improve every individual question.

**3. More retrieval techniques do not automatically mean better results.**

The multi-hop question performed differently across configurations.

This demonstrated that retrieval improvements must be evaluated across different question types, not just through a single aggregate metric.

**4. Metadata handling matters.**

During development, adding engineering documents caused an incident postmortem to disappear from search.

The problem was caused by inconsistent document status interpretation.

The solution was to centralize document status management in a single manifest file.

These findings are documented in `results.md`.

---

## 10. Known Limitations

This project is an experimental RAG system, and several limitations remain.

- **Partial answer evaluation:** Not all 40 questions have been evaluated in one complete, consistent run. Some results come from an earlier baseline.
- **File-level retrieval metrics:** A correct document with an incorrect section can still count as a successful retrieval.
- **Rule-based query routing:** The current router uses keyword-based rules. This is predictable but may become difficult to maintain as the number of data sources increases.
- **LLM-as-a-Judge limitations:** The evaluation model may produce biased or inconsistent judgments. In some cases, the judge fell back to a model from the same family as the answer model.
- **Multi-hop performance:** Combining information from multiple documents remains a weaker area, with 72% accuracy in the evaluated multi-hop questions.

These limitations are intentionally documented because identifying failure cases is an important part of developing reliable AI systems.

---

## 11. Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application logic |
| ChromaDB | Vector storage and similarity search |
| Sentence Transformers | Local embedding generation |
| BAAI/bge-m3 | Embedding model |
| BM25 | Keyword-based retrieval |
| Reciprocal Rank Fusion | Combining retrieval rankings |
| OpenRouter | LLM API integration |
| Gemma 4 31B | Primary answer generation model |
| SQLite | Structured data querying |
| pypdf | PDF text extraction |

**No RAG framework is used.**

The retrieval, chunking, indexing, routing, and evaluation components are implemented in plain Python.

This was an intentional decision to keep the architecture transparent and make each component independently understandable, testable, and measurable.

---

## 12. Project Structure

```text
rag-app/
│
├── src/
│   ├── config.py
│   ├── chunking.py
│   ├── indexing.py
│   ├── bm25.py
│   ├── retrieval.py
│   ├── router.py
│   ├── sql_tool.py
│   ├── llm.py
│   ├── rag.py
│   ├── eval_retrieval.py
│   ├── eval_answers.py
│   ├── debug_query.py
│   └── ablation_status_filter.py
│
├── docs/
│   ├── product/
│   ├── policies/
│   ├── hr/
│   ├── engineering/
│   ├── meetings/
│   └── support/
│
├── metadata/
│   └── documents_manifest.csv
│
├── eval/
│   └── eval_set.jsonl
│
├── results.md
├── requirements.txt
└── README.md
```

### Main Components

| File | Responsibility |
|---|---|
| `config.py` | Central application configuration |
| `chunking.py` | Document normalization and chunk creation |
| `indexing.py` | Embedding generation and vector indexing |
| `bm25.py` | Keyword-based retrieval |
| `retrieval.py` | Dense search, BM25, RRF, and diversity |
| `router.py` | Selecting document or SQL retrieval |
| `sql_tool.py` | Structured data querying |
| `llm.py` | LLM communication, retries, and fallback models |
| `rag.py` | End-to-end question-answering pipeline |
| `eval_retrieval.py` | Retrieval performance evaluation |
| `eval_answers.py` | Answer evaluation using an LLM judge |
| `debug_query.py` | Inspecting retrieval rankings |
| `ablation_status_filter.py` | Comparing document status filtering |

---

## 13. Getting Started

### Requirements

- Python 3.10 or later
- OpenRouter API key
- Internet connection for model downloads and API requests

### Installation

Clone the repository:

```bash
git clone https://github.com/yavuzibr/rag-app.git
cd rag-app
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it:

**Windows PowerShell**

```powershell
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

### Environment Configuration

Configure your OpenRouter API key:

```env
OPENROUTER_API_KEY=your_api_key
```

### Build the Index

```bash
python src/indexing.py
```

This processes the documents, generates embeddings, and stores them in Chroma.

**Note:** The first run downloads the BGE-M3 embedding model, which requires approximately 2 GB of disk space.

### Ask Questions

```bash
python src/rag.py
```

This runs the question-answering pipeline with four sample questions.

### Run Retrieval Evaluation

```bash
python src/eval_retrieval.py
```

This evaluates retrieval performance without making LLM API calls.

### Run Answer Evaluation

```bash
python src/eval_answers.py
```

Answer evaluation uses LLM API requests. It may require approximately 80 requests depending on the evaluation configuration.

To resume an interrupted evaluation:

```bash
python src/eval_answers.py --resume
```

### Additional Experiments

Compare dense retrieval configurations:

```bash
python src/eval_retrieval.py dense nodiv
```

Inspect retrieval results for a specific question:

```bash
python src/debug_query.py Q021
```

Compare document status filtering:

```bash
python src/ablation_status_filter.py
```

---


**Author:** [Yavuz İbrahim](https://github.com/yavuzibr)

**Repository:** [github.com/yavuzibr/rag-app](https://github.com/yavuzibr/rag-app)
