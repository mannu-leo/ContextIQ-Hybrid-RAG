from pathlib import Path
import pytest
from src.documents import chunks, extract
from src.answers import Response, Claim, validate
from src.search import Index, MODES

pdf = Path(__file__).with_name("CS-notes.pdf").read_bytes()


def test_overlap():
    assert list(chunks("a b c d e", 3, 1)) == ["a b c", "c d e"]
    assert list(chunks("")) == []
    with pytest.raises(ValueError):
        list(chunks("x", 2, 2))


def test_pages():
    items = extract("notes", pdf)
    assert len(items) == 10
    assert items[0]["page"] == 1 and "Deadlock" in items[0]["text"]


def test_citation():
    result = Response(
        extra="",
        missing="",
        claims=[Claim(sentence="Sample", source_id=1, quote="fact")],
    )
    assert validate(result, [{"text": "fact"}]) == [("Sample", 1, "fact")]
    with pytest.raises(ValueError):
        validate(result, [])


@pytest.mark.models
def test_pipeline(tmp_path):
    db = Index(str(tmp_path))
    assert db.add("notes", pdf) == 10
    assert db.add("copy", pdf) == 0
    db.db.close()
    db = Index(str(tmp_path))
    for mode in MODES:
        assert (
            db.search("What are the four conditions for deadlock?", mode)[0]["page"]
            == 1
        )
    db.cached("deadlock")
    db.cached("deadlock")
    assert db.cached.cache_info().hits == 1
    db.clear()
    assert not db.sources()
    assert db.cached.cache_info().currsize == 0
    db.db.close()
    db = Index(str(tmp_path))
    assert not db.sources()
    db.db.close()


def test_history(tmp_path):
    from src.history import History

    path = tmp_path / "history.sqlite"
    store = History(path)
    for i in range(51):
        store.save(dict(mode="Hybrid", ms=3.2, cached=False, question=str(i)))
    rows = History(path).recent()
    assert len(rows) == 50 and rows[0][1]["question"] == "50"
    store.clear()
    assert not store.recent()


def test_partial(monkeypatch):
    import requests
    from src.answers import generate

    class Fake:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            text = '{"claims":[{"sentence":"All or nothing","source_id":1,"quote":"all or nothing"}],"missing":"Consistency","extra":"More"}'
            return {"candidates": [{"content": {"parts": [{"text": text}]}}]}

    monkeypatch.setattr(requests, "post", lambda *a, **k: Fake())
    claims, missing, extra = generate(
        "Compare", [{"text": "Atomicity is all or nothing."}]
    )
    assert (
        claims == [("All or nothing", 1, "all or nothing")]
        and missing == "Consistency"
        and not extra
    )


def test_bad_quote():
    claim = Claim(sentence="Invented", source_id=1, quote="not present")
    with pytest.raises(ValueError):
        validate(Response(extra="", missing="", claims=[claim]), [{"text": "actual"}])


@pytest.mark.models
def test_same_page():
    from src.focus import focus

    page = extract("notes", pdf)[3]
    a, b = [
        focus(q, [page, page], 1)[0]["excerpt"]
        for q in ("What is atomicity?", "What is durability?")
    ]
    assert "rolled back" in a and "crash" in b and a != b
