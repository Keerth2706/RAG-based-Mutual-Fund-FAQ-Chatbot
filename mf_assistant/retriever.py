"""Hybrid retriever over the small corpus: TF-IDF (+ Gemini embeddings when available)
with scheme-aware boosting so a question about one scheme never cites another."""
from __future__ import annotations

import json
import pickle
from dataclasses import dataclass

import numpy as np

from . import config
from .guardrails import QueryAnalysis
from .llm import embed_texts, has_api_key

STRUCTURED_FACTS = {"expense_ratio", "exit_load", "min_sip", "lock_in", "riskometer", "benchmark", "nav", "aum", "fund_manager", "inception"}


@dataclass
class Hit:
    chunk: dict
    score: float


class Retriever:
    def __init__(self) -> None:
        idx = config.INDEX_DIR
        if not (idx / "chunks.json").exists():
            raise FileNotFoundError("Index not found. Run `python ingest.py` first.")
        self.chunks: list[dict] = json.loads((idx / "chunks.json").read_text(encoding="utf-8"))
        self.sources: dict = json.loads((idx / "sources.json").read_text(encoding="utf-8"))
        with open(idx / "tfidf.pkl", "rb") as f:
            t = pickle.load(f)
        self.vectorizer, self.tfidf = t["vectorizer"], t["matrix"]
        emb = idx / "embeddings.npy"
        self.emb = np.load(emb) if emb.exists() and has_api_key() else None
        if self.emb is not None and len(self.emb) != len(self.chunks):
            self.emb = None  # stale

    @property
    def mode(self) -> str:
        return "hybrid (TF-IDF + Gemini embeddings)" if self.emb is not None else "TF-IDF"

    def search(self, q: QueryAnalysis, k: int = 5, per_source: int = 2) -> list[Hit]:
        query = f"{q.text} {q.expansion}".strip()
        sparse = (self.tfidf @ self.vectorizer.transform([query]).T).toarray().ravel()
        if sparse.max() > 0:
            sparse = sparse / sparse.max()
        score = sparse
        if self.emb is not None:
            try:
                qv = embed_texts([query], task_type="RETRIEVAL_QUERY")[0]
                dense = self.emb @ qv
                score = 0.35 * sparse + 0.65 * dense
            except Exception:
                pass  # fall back to sparse only

        score = score.copy()
        wants_structured = bool(STRUCTURED_FACTS & set(q.facts))
        for i, c in enumerate(self.chunks):
            if q.schemes:
                if c["scheme"] in q.schemes:
                    score[i] += 0.30
                elif c["scheme"] != "general":
                    score[i] = -1.0  # never cite a different scheme
            elif c["scheme"] != "general":
                score[i] -= 0.10  # generic question -> prefer AMFI/SEBI/general pages
            if c["doc_type"] == "scheme_page" and wants_structured:
                score[i] += 0.25
            if c["doc_type"] == "kim":
                score[i] -= 0.05  # long legal text; use when the page lacks the fact
            if "statement" in q.facts and c["doc_type"] == "statement_guide":
                score[i] += 0.20

        hits, used = [], {}
        for i in np.argsort(-score):
            if score[i] <= 0:
                break
            sid = self.chunks[i]["source_id"]
            if used.get(sid, 0) >= per_source:
                continue
            used[sid] = used.get(sid, 0) + 1
            hits.append(Hit(self.chunks[i], float(score[i])))
            if len(hits) == k:
                break
        return hits
