"""Measure retrieval separately from generation. No API calls to Gemini."""

import csv
import io
import json
from pathlib import Path
from statistics import median, mean
from time import perf_counter_ns
from .search import Index
from .documents import OVERLAP

ROOT = Path(__file__).resolve().parents[1]
METHODS = ("BM25", "Semantic", "Hybrid", "Focused")


def words(hits):
    return sum(len(h["text"].split()) for h in hits)


def library_size(index):
    # Page boundaries restart the sliding window.
    total = chunks = 0
    offset = None
    while True:
        batch, offset = index.db.scroll(
            index.name, limit=256, offset=offset, with_payload=["text", "part"]
        )
        for point in batch:
            p = point.payload
            total += len(p["text"].split()) - (OVERLAP if p["part"] else 0)
            chunks += 1
        if offset is None:
            return total, chunks


def measure(index, question, method):
    start = perf_counter_ns()
    hits = index.cached(question, method)
    elapsed = perf_counter_ns() - start
    timings = []
    for _ in range(7):
        start = perf_counter_ns()
        index.cached(question, method)
        timings.append(perf_counter_ns() - start)
    return hits, elapsed / 1e6, median(timings) / 1e6


def run(progress=lambda *args: None, methods=METHODS):
    tasks = json.loads((ROOT / "questions.json").read_text(encoding="utf8"))
    index = Index()
    rows = []
    try:
        index.add("CS-notes.pdf", (ROOT / "CS-notes.pdf").read_bytes())
        total, _ = library_size(index)
        for method in methods:
            index.search("warm up", method)
            for task in tasks:
                q = task["question"]
                index.cached.cache_clear()
                hits, elapsed, cached = measure(index, q, method)
                pages = [h["page"] for h in hits]
                rank = pages.index(task["page"]) + 1 if task["page"] in pages else 0
                rows.append(
                    dict(
                        method=method,
                        question=q,
                        expected_page=task["page"],
                        rank=rank,
                        pages=" ".join(map(str, pages)),
                        library_words=total,
                        selected_words=words(hits),
                        fresh_ms=elapsed,
                        cached_ms=cached,
                    )
                )
                progress(len(rows), len(tasks) * len(methods), method)
    finally:
        index.db.close()
    return rows


def summarize(rows):
    data = []
    for mode in METHODS:
        group = [r for r in rows if r["method"] == mode]
        if not group:
            continue
        ranks = [r["rank"] for r in group]
        data.append(
            dict(
                mode=mode,
                n=len(group),
                first=ranks.count(1),
                top=sum(bool(i) for i in ranks),
                mrr=mean(1 / i if i else 0 for i in ranks),
                ms=median(r["fresh_ms"] for r in group),
                cached=median(r["cached_ms"] for r in group),
                reduction=mean(
                    1 - r["selected_words"] / r["library_words"] for r in group
                ),
            )
        )
    return data


def export(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


if __name__ == "__main__":
    results = run()
    print(summarize(results))
    Path("benchmark-run.json").write_text(
        json.dumps(results, indent=2), encoding="utf8"
    )
