"""One Qdrant point per chunk, with two named vectors."""

from functools import lru_cache
from uuid import uuid5, NAMESPACE_URL
from qdrant_client import QdrantClient, models as m
from .documents import extract

DENSE = "sentence-transformers/all-MiniLM-L6-v2"
SPARSE = "Qdrant/bm25"
MODES = ["Focused", "Hybrid", "BM25", "Semantic"]


class Index:
    def __init__(self, path=None):
        self.db = QdrantClient(path=path) if path else QdrantClient(":memory:")
        self.name = "contextiq"
        self.create()
        self.cached = lru_cache(maxsize=64)(self.search)

    def create(self):
        if not self.db.collection_exists(self.name):
            self.db.create_collection(
                self.name,
                vectors_config={
                    "dense": m.VectorParams(size=384, distance=m.Distance.COSINE)
                },
                sparse_vectors_config={
                    "sparse": m.SparseVectorParams(modifier=m.Modifier.IDF)
                },
            )

    def clear(self):
        self.db.delete(
            collection_name=self.name,
            points_selector=m.FilterSelector(filter=m.Filter(must=[])),
            wait=True,
        )
        self.cached.cache_clear()

    def sources(self):
        result, offset = {}, None
        while True:
            points, offset = self.db.scroll(
                self.name, offset=offset, limit=256, with_payload=["digest", "source"]
            )
            for p in points:
                result[p.payload["digest"]] = p.payload["source"]
            if offset is None:
                return result

    def add(self, name, data):
        records = extract(name, data)
        digest = records[0]["digest"]
        if digest in self.sources():
            return 0
        points = []
        for r in records:
            key = f"{digest}/{r['page']}/{r['part']}"
            points.append(
                m.PointStruct(
                    id=str(uuid5(NAMESPACE_URL, key)),
                    payload=r,
                    vector={
                        "dense": m.Document(text=r["text"], model=DENSE),
                        "sparse": m.Document(text=r["text"], model=SPARSE),
                    },
                )
            )
        self.cached.cache_clear()
        self.db.upsert(self.name, points=points, wait=True)
        return len(points)

    def search(self, question, mode="Hybrid", k=5):
        if not question.strip() or mode not in MODES:
            raise ValueError("Enter a question and select a search mode.")
        if mode == "Focused":
            from .focus import focus

            return focus(question, self.search(question, "Hybrid", max(20, k)), k)
        queries = {
            "dense": m.Document(text=question, model=DENSE),
            "sparse": m.Document(text=question, model=SPARSE),
        }
        if mode == "Hybrid":
            candidates = [
                m.Prefetch(query=q, using=key, limit=max(10, k))
                for key, q in queries.items()
            ]
            args = dict(prefetch=candidates, query=m.FusionQuery(fusion=m.Fusion.RRF))
        else:
            key = "dense" if mode == "Semantic" else "sparse"
            args = dict(query=queries[key], using=key)
        hits = self.db.query_points(
            self.name, limit=k, with_payload=True, **args
        ).points
        return [dict(h.payload, score=h.score) for h in hits]
