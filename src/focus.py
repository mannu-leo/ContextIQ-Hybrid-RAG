"""Rerank full passages, then find the closest sentence within the winner."""

import re
from functools import lru_cache


@lru_cache(maxsize=1)
def model():
    from fastembed.rerank.cross_encoder import TextCrossEncoder

    return TextCrossEncoder("Xenova/ms-marco-MiniLM-L-6-v2", threads=2)


def norm(text):
    return " ".join(text.casefold().split())


def unique(hits):
    seen = set()
    for h in hits:
        key = norm(h["text"])
        if key not in seen:
            seen.add(key)
            yield h


def focus(question, hits, k):
    hits = list(unique(hits))
    if not hits:
        return []
    scorer = model()
    scores = scorer.rerank(question, [h["text"] for h in hits])
    ranked = sorted(
        [dict(h, score=float(s)) for h, s in zip(hits, scores)],
        key=lambda h: -h["score"],
    )[:k]
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", ranked[0]["text"])[:24]
    ranks = list(scorer.rerank(question, sentences))
    ranked[0]["excerpt"] = sentences[max(range(len(ranks)), key=ranks.__getitem__)]
    return ranked
