"""Evaluate retrieval only. Uses a fresh, isolated in-memory collection."""

import json
import statistics
from pathlib import Path
from time import perf_counter
from src.search import Index, MODES


def main():
    db = Index()
    db.add("CS-notes.pdf", Path(__file__).with_name("CS-notes.pdf").read_bytes())
    questions = json.loads(Path(__file__).with_name("questions.json").read_text())
    print("Mode      Hit@1  Hit@5  MRR@5  Median ms")
    for mode in MODES:
        db.search("warmup", mode)
        rr, times = [], []
        for item in questions:
            start = perf_counter()
            hits = db.search(item["question"], mode)
            times.append(1000 * (perf_counter() - start))
            rr.append(
                next(
                    (1 / i for i, h in enumerate(hits, 1) if h["page"] == item["page"]),
                    0,
                )
            )
        print(
            f"{mode:9} {rr.count(1)/len(rr):.0%}    {sum(map(bool, rr))/len(rr):.0%}    "
            f"{statistics.mean(rr):.3f}  {statistics.median(times):.1f}"
        )
    db.db.close()


if __name__ == "__main__":
    main()
