import csv
import io
from pathlib import Path
from statistics import mean
import pytest
from src.live import read_cases, aggregate, compare, safe_csv

ROOT = Path(__file__).resolve().parent


@pytest.mark.parametrize(
    "data",
    [
        b"question,pages\nX,0",
        b"question,pages\nX,4\nX,7",
        b"question,pages\nX,abc",
        b"query,page\nX,2",
        b"question,pages\n",
        b"question,pages\nX,5,6",
    ],
)
def test_label_validation(data):
    with pytest.raises(ValueError):
        read_cases(data)


def test_multi_page():
    assert read_cases(b'question,pages\n"X, Y",2|3\n') == [("X, Y", {2, 3})]


class FakeIndex:
    def search(self, q, mode):
        if q == "absent":
            return []
        return [
            dict(text="Hello world", digest=doc, source=doc + ".pdf", page=4)
            for doc in ("book1", "book2")
        ]


def test_same_page_other_document_and_miss():
    cases = [("where", {4}), ("absent", {4})]
    rows = compare(FakeIndex(), 100, cases, ["Hybrid"], "book2")
    assert [r["rank"] for r in rows] == [2, 0]
    summary = aggregate(rows)[0]
    assert summary["Hit@1"] == "0/2" and summary["Hit@5"] == "1/2"
    assert summary["MRR@5"] == 0.25 and summary["Reduction"] == "96.00%"


def test_unlabelled():
    rows = compare(FakeIndex(), 100, [("=sum(1)", set())], ["Hybrid"])
    assert "Hit@1" not in aggregate(rows)[0]
    assert next(csv.DictReader(io.StringIO(safe_csv(rows))))["question"].startswith(
        "'="
    )


def test_report_matches_published_numbers():
    gold = read_cases((ROOT / "docs" / "think-python-labels.csv").read_bytes())
    rows = list(
        csv.DictReader(
            (ROOT / "docs" / "think-python.csv")
            .read_text(encoding="utf-8-sig")
            .splitlines()
        )
    )
    assert len(rows) == 80 and len(gold) == 20
    for name, top1, top5 in [
        ("BM25", 10, 17),
        ("Semantic", 16, 20),
        ("Hybrid", 15, 20),
        ("Focused", 14, 20),
    ]:
        part = [r for r in rows if r["mode"] == name]
        assert len(part) == 20
        ranks = []
        for r, (q, pages) in zip(part, gold):
            assert q == r["question"]
            rank = next(
                (
                    i
                    for i, p in enumerate(r["retrieved_pages"].split("/"), 1)
                    if int(p) in pages
                ),
                0,
            )
            assert int(r["rank"]) == rank
            ranks.append(rank)
        assert ranks.count(1) == top1 and sum(bool(r) for r in ranks) == top5
        if name == "Hybrid":
            assert mean(int(r["selected_words"]) for r in part) == pytest.approx(516.9)
