"""Independent Think Python 2e retrieval test. Run next to ContextIQ app.py."""

import sys
import csv
import hashlib
from pathlib import Path
from time import perf_counter
from statistics import mean, median
from src.benchmarks import measure, words, library_size
from src.search import Index

ROOT = Path(__file__).resolve().parent
EXPECTED = "6033000bac3f9268ad75ee041bf8e5d9a3bc8a33bb156399cbd014918cb59f94"
# Physical PDF pages, counted from one. Freeze these before running the benchmark.
CASES = [
    (
        "What does int do to the fractional part of a floating-point value?",
        [39],
        "It truncates toward zero rather than rounding to the nearest integer.",
    ),
    (
        "What information is inside a frame in a stack diagram?",
        [45],
        "Parameters and local variables. The function name labels the frame.",
    ),
    (
        "What stops infinite recursion in Python?",
        [67],
        "Python raises an error at its recursion limit.",
    ),
    (
        "How can I leave a loop halfway through its body?",
        [88],
        "Use break to leave the enclosing loop.",
    ),
    (
        "Why does the square root algorithm use epsilon?",
        [89],
        "It stops when successive approximations are sufficiently close.",
    ),
    (
        "Why can’t I replace one character of a string by assigning to its index?",
        [96],
        "Strings are immutable. Build a new string.",
    ),
    (
        "How does the word list example remove the newline after readline?",
        [106],
        "Call strip on the line.",
    ),
    (
        "Why does assigning t = t.sort() lose my list reference?",
        [114, 121],
        "sort modifies the list in place and returns None.",
    ),
    (
        "If b = a and I mutate the list through b, why does a change too?",
        [118, 119],
        "Both names refer to the same mutable list.",
    ),
    (
        "Why are lists unsuitable as dictionary keys?",
        [130],
        "Lists are mutable and unhashable. A changing key could invalidate lookup.",
    ),
    (
        "How does memoization avoid repeated work in recursive Fibonacci?",
        [131, 132],
        "Look up previously computed results in a dictionary before recursing.",
    ),
    (
        "What punctuation makes a one-element tuple?",
        [137],
        "A trailing comma. Parentheses alone are insufficient.",
    ),
    (
        "How many pairs does zip produce for sequences of unequal length?",
        [141],
        "It stops at the shorter input by default.",
    ),
    (
        "What does the pickle module do for storing objects in a database?",
        [164],
        "It serializes objects to bytes and reconstructs them later.",
    ),
    (
        "How does deepcopy differ from a shallow copy for nested objects?",
        [174],
        "Deep copying recursively copies referenced objects. A shallow copy shares nested references.",
    ),
    (
        "What should the __str__ method return?",
        [187],
        "A string representation of the object.",
    ),
    (
        "What does defaultdict do when a missing key is accessed with brackets?",
        [210, 211],
        "With a factory configured it creates and stores a default value.",
    ),
    (
        "Why do programmers analyze algorithms before choosing a design?",
        [223],
        "To predict and compare performance and guide design choices.",
    ),
    (
        "What condition must a sequence satisfy for bisection search?",
        [227],
        "The sequence must already be ordered.",
    ),
    (
        "What is the time complexity of bisection search?",
        [227],
        "Logarithmic, O(log n).",
    ),
]
NEGATIVES = [
    "Who won the 2011 Cricket World Cup?",
    "How many attention heads does the original Transformer use?",
]


def score(index, methods):
    total, chunks = library_size(index)
    print(f"Indexed {total:,} extracted words in {chunks:,} passages.", flush=True)
    rows = []
    for mode in methods:
        print(f"Testing {mode} ...", flush=True)
        index.search("warm up", mode)
        results = []
        for num, (q, expected, answer) in enumerate(CASES, 1):
            index.cached.cache_clear()
            hits, ms, cached = measure(index, q, mode)
            pages = [h["page"] for h in hits]
            rank = next((j for j, p in enumerate(pages, 1) if p in expected), 0)
            results.append(
                dict(
                    mode=mode,
                    id=num,
                    question=q,
                    reference=answer,
                    target_pages=" / ".join(map(str, expected)),
                    retrieved_pages=" / ".join(map(str, pages)),
                    rank=rank,
                    library_words=total,
                    selected_words=words(hits),
                    fresh_ms=round(ms, 4),
                    cache_us=round(cached * 1000, 4),
                )
            )
        ranks = [r["rank"] for r in results]
        n = len(ranks)
        print(
            f"{mode:9} Hit@1 {ranks.count(1)}/{n} | Hit@5 {sum(map(bool,ranks))}/{n} | "
            f"MRR@5 {mean(1/r if r else 0 for r in ranks):.3f} | "
            f"median {median(r['fresh_ms'] for r in results):.2f} ms | "
            f"mean context reduction {1-mean(r['selected_words'] for r in results)/total:.2%}",
            flush=True,
        )
        rows.extend(results)
    return rows


def main():
    from datetime import datetime

    paths = [x for x in sys.argv[1:] if x != "--quick"]
    path = Path(paths[0]) if paths else ROOT / "thinkpython2.pdf"
    if not path.exists():
        sys.exit(
            "Save https://greenteapress.com/thinkpython2/thinkpython2.pdf beside this script as thinkpython2.pdf, or provide the PDF path as argument."
        )
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != EXPECTED:
        sys.exit(
            "Different PDF version. Use the supplied thinkpython2.pdf for matching page labels."
        )
    methods = ["BM25", "Semantic", "Hybrid"]
    if "--quick" not in sys.argv:
        methods.append("Focused")
    print(
        "Building a temporary index for the 244-page book. First run can take several minutes.",
        flush=True,
    )
    index = Index()
    try:
        start = perf_counter()
        index.add("thinkpython2.pdf", data)
        print(f"Indexing took {perf_counter()-start:.1f} s.")
        rows = score(index, methods)
    finally:
        index.db.close()
    dest = ROOT / ("think-results-" + datetime.now().strftime("%Y%m%d-%H%M%S") + ".csv")
    with dest.open("x", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print("Saved", dest)
    print(
        "This measures retrieval only. Inspect any rank 0 misses and manually grade Gemini with the answer key."
    )


if __name__ == "__main__":
    main()
