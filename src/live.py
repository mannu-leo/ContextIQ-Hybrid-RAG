"""Live evaluations use the user's real index without warming its LRU cache."""

import csv
import io
from statistics import median, mean
from time import perf_counter_ns
from .benchmarks import words


def read_cases(data):
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
    if reader.fieldnames != ["question", "pages"]:
        raise ValueError("Use the template header question,pages.")
    cases = []
    for row in reader:
        question = row["question"].strip()
        if not question or len(question) > 600 or None in row or row["pages"] is None:
            raise ValueError(
                f"Check CSV row {reader.line_num}. Quote questions containing commas."
            )
        try:
            pages = {int(p) for p in row["pages"].split("|")}
        except ValueError:
            raise ValueError(
                f"Use positive page numbers separated by | on row {reader.line_num}."
            ) from None
        if min(pages) < 1:
            raise ValueError("PDF page numbers start at 1.")
        cases.append((question, pages))
    if not 1 <= len(cases) <= 100:
        raise ValueError("Use between 1 and 100 labelled questions.")
    if len({q.casefold() for q, _ in cases}) != len(cases):
        raise ValueError("Use one row per question. Separate acceptable pages with |.")
    return cases


def compare(index, total, cases, methods, target=None, progress=lambda *args: None):
    """Use the complete library as candidates. A match needs both document and page."""
    rows = []
    for method in methods:
        index.search("warm up", method)
        for q, pages in cases:
            start = perf_counter_ns()
            hits = index.search(q, method)
            elapsed = (perf_counter_ns() - start) / 1e6
            rank = (
                next(
                    (
                        i
                        for i, h in enumerate(hits, 1)
                        if h["digest"] == target and h["page"] in pages
                    ),
                    0,
                )
                if target
                else None
            )
            rows.append(
                dict(
                    method=method,
                    question=q,
                    rank=rank,
                    expected="|".join(map(str, sorted(pages))),
                    target=target or "",
                    retrieved=" · ".join(
                        f"{h['source']} ({h['digest'][:8]}) p.{h['page']}" for h in hits
                    ),
                    selected_words=words(hits),
                    library_words=total,
                    fresh_ms=elapsed,
                    empty=not hits,
                )
            )
            progress(len(rows), len(methods) * len(cases), method)
    return rows


def aggregate(rows):
    table = []
    for method in dict.fromkeys(row["method"] for row in rows):
        group = [r for r in rows if r["method"] == method]
        n = len(group)
        ranks = [r["rank"] for r in group]
        nonempty = [r for r in group if not r["empty"]]
        entry = {
            "Method": method,
            "Median ms": round(median(r["fresh_ms"] for r in group), 2),
        }
        if ranks[0] is not None:
            entry.update(
                {
                    "Hit@1": f"{ranks.count(1)}/{n}",
                    "Hit@5": f"{sum(map(bool,ranks))}/{n}",
                    "MRR@5": round(mean(1 / r if r else 0 for r in ranks), 3),
                }
            )
        entry["No result"] = n - len(nonempty)
        entry["Mean words"] = (
            round(mean(r["selected_words"] for r in nonempty), 1) if nonempty else None
        )
        entry["Reduction"] = (
            f'{mean(1-r["selected_words"]/r["library_words"] for r in nonempty):.2%}'
            if nonempty
            else "—"
        )
        table.append(entry)
    return table


def safe_csv(rows):
    """Prevent text taken from questions or filenames being interpreted as formulas."""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]))
    writer.writeheader()
    for row in rows:
        writer.writerow(
            {
                k: (
                    "'" + v
                    if isinstance(v, str)
                    and v.lstrip().startswith(("=", "+", "-", "@"))
                    else v
                )
                for k, v in row.items()
            }
        )
    return buf.getvalue()
