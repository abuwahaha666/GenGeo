"""Hybrid retrieval: BM25 (from scratch) + optional dense embeddings, fused with RRF.

Chunks carry document metadata (doc_id, status, date) so the agent can notice
superseded revisions instead of blindly trusting the top hit.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from ..config import settings

TOKEN_RE = re.compile(r"[a-z0-9']+(?:\.[0-9]+)?")


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    title: str
    status: str
    date: str
    text: str


def parse_front_matter(raw: str) -> tuple[dict, str]:
    if not raw.startswith("---"):
        return {}, raw
    _, fm, body = raw.split("---", 2)
    meta = {}
    for line in fm.strip().splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta, body.strip()


def chunk_text(text: str, size: int, overlap: int) -> list[str]:
    """Paragraph-aware chunking: pack paragraphs up to `size` chars, carry `overlap` chars."""
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks, cur = [], ""
    for p in paras:
        if cur and len(cur) + len(p) > size:
            chunks.append(cur)
            cur = cur[-overlap:] + "\n\n" + p
        else:
            cur = f"{cur}\n\n{p}" if cur else p
    if cur:
        chunks.append(cur)
    return chunks


def load_corpus(corpus_dir: Path) -> list[Chunk]:
    chunks: list[Chunk] = []
    for path in sorted(corpus_dir.glob("*.md")):
        meta, body = parse_front_matter(path.read_text(encoding="utf-8"))
        doc_id = meta.get("doc_id", path.stem)
        for i, piece in enumerate(chunk_text(body, settings.chunk_chars, settings.chunk_overlap)):
            chunks.append(Chunk(
                chunk_id=f"{doc_id}#{i}", doc_id=doc_id, title=meta.get("title", path.stem),
                status=meta.get("status", "n/a"), date=meta.get("date", "n/a"), text=piece,
            ))
    return chunks


class BM25:
    def __init__(self, docs: list[list[str]], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.docs = docs
        self.tf = [Counter(d) for d in docs]
        self.avgdl = sum(map(len, docs)) / max(len(docs), 1)
        df = Counter(t for d in docs for t in set(d))
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def scores(self, query: list[str]) -> list[float]:
        out = []
        for tf, doc in zip(self.tf, self.docs):
            s, dl = 0.0, len(doc)
            for t in query:
                if t not in tf:
                    continue
                f = tf[t]
                s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
            out.append(s)
        return out


def rrf(rankings: list[list[int]], k: int = 60) -> dict[int, float]:
    fused: dict[int, float] = {}
    for ranking in rankings:
        for rank, idx in enumerate(ranking):
            fused[idx] = fused.get(idx, 0.0) + 1.0 / (k + rank + 1)
    return fused


class HybridRetriever:
    def __init__(self, corpus_dir: Path | None = None, embed_model: str | None = None):
        self.chunks = load_corpus(corpus_dir or settings.corpus_dir)
        self.bm25 = BM25([tokenize(c.title + " " + c.text) for c in self.chunks])
        self.embed_model = embed_model if embed_model is not None else settings.embed_model
        self.vectors = None
        if self.embed_model:
            from ..llm import embed
            self.vectors = embed([c.text for c in self.chunks], self.embed_model)

    def _dense_ranking(self, query: str) -> list[int]:
        from ..llm import embed
        q = embed([query], self.embed_model)[0]

        def cos(a, b):
            na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(x * x for x in b))
            return sum(x * y for x, y in zip(a, b)) / (na * nb + 1e-12)

        sims = [cos(q, v) for v in self.vectors]
        return sorted(range(len(sims)), key=lambda i: -sims[i])

    def search(self, query: str, k: int = 4) -> list[Chunk]:
        bm = self.bm25.scores(tokenize(query))
        rankings = [[i for i in sorted(range(len(bm)), key=lambda i: -bm[i]) if bm[i] > 0]]
        if self.vectors is not None:
            rankings.append(self._dense_ranking(query))
        fused = rrf(rankings)
        top = sorted(fused, key=lambda i: -fused[i])[:k]
        return [self.chunks[i] for i in top]

    def get_document(self, doc_id: str) -> str | None:
        parts = [c.text for c in self.chunks if c.doc_id == doc_id]
        return "\n\n".join(parts) if parts else None


def format_hits(hits: list[Chunk]) -> str:
    if not hits:
        return "No results."
    return "\n\n".join(
        f"[{c.chunk_id}] {c.title} | date={c.date} | status={c.status}\n{c.text}" for c in hits
    )
