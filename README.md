


# ContextIQ
![Python](https://img.shields.io/badge/Python-3.12-blue)
![Streamlit](https://img.shields.io/badge/Streamlit-Frontend-red)
![Qdrant](https://img.shields.io/badge/Qdrant-VectorDB-purple)
![RAG](https://img.shields.io/badge/RAG-Hybrid-green)
![Tests](https://github.com/mannu-leo/ContextIQ-Hybrid-RAG/actions/workflows/tests.yml/badge.svg)

Search across PDFs, inspect the passages behind an answer, and compare retrieval methods on your own questions. The search engine runs locally using Python, Qdrant and FastEmbed. Gemini can optionally generate an answer with page references.

## Demo

Watch ContextIQ retrieve relevant passages, generate cited
answers, and compare retrieval performance in 48 seconds.

https://github.com/user-attachments/assets/d7ed4bda-6c58-46c4-84fb-3bc847cb6e66


**A question that separates the methods**  
For “Why are lists unsuitable as dictionary keys?” the reference page in *Think Python* is PDF page 130. BM25 missed it in its first five results. Semantic returned it first and Hybrid returned it second. [Inspect all 80 searches](docs/think-python.csv).

![ContextIQ sample benchmark, showing ranking and retrieval latency](docs/benchmark.png)

![ContextIQ Hybrid RAG Search](docs/contextiq-search.png)

## Run locally

Use Python 3.12 in a clean environment. From this repository's root on Windows PowerShell, run

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

On Linux or macOS, run

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

Use the address printed in your terminal. Local search requires no API key. FastEmbed downloads model files on first use. Focused mode downloads an additional reranker. Only one Streamlit server can use a local database folder at a time.

## Try the demo

1. Click **Load sample notes**, choose **Hybrid** and search for “What does atomicity guarantee?” Check the page 4 passage.
2. Repeat the question in the same mode. Look for **Cached**. The retrieval cache stores up to 64 entries and resets when the index changes. Each Gemini request is separate.
3. Open **Benchmarks → My PDFs**. Enable **Score expected source pages**, select CS-notes.pdf and upload [sample-labels.csv](docs/sample-labels.csv). Compare methods and export the results. Without page labels, type one question per line for a timing and context comparison.
4. Open **Benchmarks → Sample notes** to see the bundled run or repeat the controlled experiment. That tab always uses the ten-page sample, independent of your current files.

## How the search works

```mermaid
flowchart TD
    A[PDF pages] --> B[Overlapping chunks]
    B --> C[(Qdrant)]
    Q[Question] --> D{Cached retrieval?}
    D -->|Yes| R[Top passages]
    D -->|No| S[Select search mode]
    S --> K[BM25]
    S --> V[MiniLM]
    C --> K
    C --> V
    K -->|Keyword only| R
    V -->|Semantic only| R
    K --> F[Reciprocal rank fusion]
    V --> F
    F -->|Hybrid| R
    F -->|Focused| X[Cross-encoder]
    X --> R
    R --> P[Inspect PDF evidence]
    R --> G[Optional Gemini response]
    G --> H[Validate quote and source ID]
```

- **Indexing.** PyMuPDF extracts text page by page. Each passage spans up to 110 words, with 20 words of overlap within a page. SHA-256 identifies duplicate file contents. Each record stores a page number, filename, digest, chunk position and two named vectors.
- **Retrieval.** Qdrant combines BM25 sparse vectors and 384-dimensional MiniLM embeddings via reciprocal rank fusion. Hybrid takes up to ten candidates per retriever for a five-result search. Focused expands the pool, removes exact duplicate text and reranks up to 20 fused candidates with a cross-encoder.
- **Generation.** Gemini receives the question and up to five passages only when enabled. A structured response must reference a valid passage and include a matching quote. Matching a quote cannot prove the claim follows from it. Optional outside knowledge is separated from document evidence.

## Retrieval experiment

One recorded Linux run on Allen Downey's [Think Python, 2nd edition](https://greenteapress.com/thinkpython2/thinkpython2.pdf), version 2.4.1. The test used **244 pages, 994 chunks and 20 hand-labelled questions**. Each method answered the same retrieval queries. The benchmark excludes generation.

| Method | Page ranked first | Page in top five | MRR@5 | Median retrieval |
|---|---:|---:|---:|---:|
| BM25 | 10/20 | 17/20 | 0.646 | 22.77 ms |
| Semantic | 16/20 | 20/20 | 0.892 | 31.32 ms |
| Hybrid | 15/20 | 20/20 | 0.867 | 50.36 ms |
| Focused | 14/20 | 20/20 | 0.833 | 1,958.70 ms |

**What I learned.** Semantic had the highest first-place hit rate on this small set. Focused added substantial latency without improving top-five coverage. For this book, start with Semantic for interactive searches. Try Hybrid when exact identifiers matter and measure the result.

Hybrid selected 516.9 words on average from 82,343 extracted words, a 99.37% reduction relative to including the whole text. This is a word-count comparison. No API bill, answer accuracy or end-to-end speedup was inferred.

[Methodology and reproduction](docs/evaluation.md) · [Question labels](docs/think-python-labels.csv) · [Recorded results](docs/think-python.csv)

## Tests

Use the Python interpreter from the environment above.

```bash
python -m pytest -q -m "not models"
python -m pytest -q
python evaluate.py
```

The first command runs checks without model downloads. The full suite also exercises persistence, retrieval and reranking. Gemini tests use mocked responses. The included GitHub Actions workflow runs the model-free suite on push and pull request. The last command evaluates the small sample.

## Configuration and limits

- Copy `.env.example` to `.env`, set `GEMINI_API_KEY` and `GEMINI_MODEL` to a model available to your account with structured JSON support, and restart to enable Gemini. Requests may incur charges. Avoid sensitive documents.
- This is a local, single-user app. Sessions share the same index. Text and vectors persist in `qdrant_storage`. Opt-in history stores up to 50 searches including text in SQLite. The sidebar can erase these records. Exported files are separate.
- Search targets selectable English text. Image-only scans need OCR first. Tables and long technical passages may lose structure. Each search stands alone. Follow-up questions should include the subject.
- An unlabelled live query can measure speed and context size only. Labelled runs require the correct file and at least one physical page per question. Avoid comparing unrelated corpora or machines.

## Source map

| File | Responsibility |
|---|---|
| [app.py](app.py) | Streamlit controls and results |
| [documents.py](src/documents.py) | PDF extraction and chunking |
| [search.py](src/search.py), [focus.py](src/focus.py) | Index, ranking, reranking and cache |
| [answers.py](src/answers.py) | Optional generation and citation validation |
| [live.py](src/live.py), [benchmarks.py](src/benchmarks.py) | Live and controlled evaluations |
| [history.py](src/history.py) | Local search history |

Built with [Qdrant](https://github.com/qdrant/qdrant-client), [FastEmbed](https://github.com/qdrant/fastembed), [Streamlit](https://github.com/streamlit/streamlit) and [PyMuPDF](https://github.com/pymupdf/PyMuPDF).
