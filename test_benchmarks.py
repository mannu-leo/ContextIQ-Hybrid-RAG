from src.benchmarks import summarize, export, library_size, ROOT, words
from src.documents import chunks
import json
from types import SimpleNamespace


def test_omit_overlap():
    text = " ".join(str(i) for i in range(301))
    records = [dict(text=s, part=i) for i, s in enumerate(chunks(text))]

    def scroll(*args, **kw):
        return [SimpleNamespace(payload=p) for p in records], None

    index = SimpleNamespace(db=SimpleNamespace(scroll=scroll), name="mock")
    assert library_size(index) == (301, 4)
    assert words(records) == 361


def test_summary():
    rows = [
        dict(
            method="Hybrid",
            rank=i,
            fresh_ms=i + 10,
            cached_ms=0.002,
            library_words=200,
            selected_words=50,
        )
        for i in [0, 1, 2]
    ]
    r = summarize(rows)[0]
    assert (r["first"], r["top"], r["mrr"], r["ms"], r["reduction"]) == (
        1,
        2,
        0.5,
        11,
        0.75,
    )


def test_reference():
    rows = json.loads((ROOT / "sample-results.json").read_text())
    assert len(rows) == 80 and len(export(rows).splitlines()) == 81
    assert all(r["n"] == 20 for r in summarize(rows))
