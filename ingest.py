"""Build the retrieval index for the Facts-Only MF Assistant.

Steps
1. Read data/sources.csv (the 15-25 official URLs).
2. For each source:
   - method=fetch_pdf  -> download the PDF (KIM) and extract text
   - method=fetch_html -> download the page and extract the main text
   - method=snapshot   -> read data/snapshots/<id>.md (pages that block scripted
                          downloads were captured from a real browser)
3. Chunk the text and save data/index/chunks.json.
4. Build a TF-IDF index (always) and, if a Gemini API key is set, dense
   embeddings (data/index/embeddings.npy) for hybrid retrieval.

Usage:  python ingest.py            (re-download fetchable sources)
        python ingest.py --offline  (only use what is already in data/raw)
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import json
import pickle
import re
import sys
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

from mf_assistant import config
from mf_assistant.llm import embed_texts, has_api_key

HEADERS = {"User-Agent": "Mozilla/5.0 (Facts-only MF FAQ assistant; educational project)"}


# ----------------------------------------------------------------------------- extract
def pdf_to_text(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    pages = [(p.extract_text() or "") for p in reader.pages]
    return "\n".join(pages)


def html_to_text(html: bytes) -> str:
    soup = BeautifulSoup(html, "html.parser")  # bytes -> bs4 detects the encoding
    for tag in soup(["script", "style", "noscript", "header", "footer", "nav", "form", "svg", "iframe"]):
        tag.decompose()
    main = soup.find("article") or soup.find("main") or soup.body or soup
    text = main.get_text("\n")
    return text


def clean(text: str) -> str:
    text = text.replace(" ", " ").replace("₹", "Rs ")
    text = re.sub(r"[ \t]+", " ", text)
    lines = [ln.strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln]
    return "\n".join(lines)


def load_source(row: dict, offline: bool) -> tuple[str, str]:
    """Return (text, captured_date)."""
    sid, method, url = row["id"], row["method"], row["url"]
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)

    if method == "snapshot":
        raw = (config.SNAPSHOT_DIR / f"{sid}.md").read_text(encoding="utf-8")
        header, _, body = raw.partition("\n---\n")
        m = re.search(r"Captured:\s*(\d{4}-\d{2}-\d{2})", header)
        return body, (m.group(1) if m else "unknown")

    ext = ".pdf" if method == "fetch_pdf" else ".html"
    path = config.RAW_DIR / f"{sid}{ext}"
    if not offline or not path.exists():
        resp = requests.get(url, headers=HEADERS, timeout=60)
        resp.raise_for_status()
        path.write_bytes(resp.content)
    date = dt.date.fromtimestamp(path.stat().st_mtime).isoformat()
    data = path.read_bytes()
    if method == "fetch_pdf":
        return pdf_to_text(data), date
    return html_to_text(data), date


# ----------------------------------------------------------------------------- chunk
def chunk_text(text: str, size: int = 900, overlap: int = 150) -> list[str]:
    """Greedy paragraph/line packing into ~size-character chunks with overlap."""
    lines = text.split("\n")
    chunks, cur = [], ""
    for ln in lines:
        while len(ln) > size:  # very long line: hard-split
            head, ln = ln[:size], ln[size:]
            if cur:
                chunks.append(cur)
                cur = cur[-overlap:]
            chunks.append((cur + "\n" + head).strip())
            cur = head[-overlap:]
        if len(cur) + len(ln) + 1 > size and cur:
            chunks.append(cur.strip())
            cur = cur[-overlap:]
        cur = (cur + "\n" + ln) if cur else ln
    if cur.strip():
        chunks.append(cur.strip())
    return [c for c in chunks if len(c) > 40]


# ----------------------------------------------------------------------------- main
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="don't re-download fetchable sources")
    ap.add_argument("--no-embed", action="store_true", help="skip Gemini embeddings")
    args = ap.parse_args()

    with open(config.SOURCES_CSV, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    chunks: list[dict] = []
    sources: dict[str, dict] = {}
    for row in rows:
        try:
            text, date = load_source(row, args.offline)
        except Exception as e:  # keep going; report at the end
            print(f"  ! {row['id']}: {e}", file=sys.stderr)
            continue
        text = clean(text)
        sources[row["id"]] = {**row, "captured": date, "chars": len(text)}
        parts = chunk_text(text)
        for i, part in enumerate(parts):
            chunks.append({
                "chunk_id": f"{row['id']}#{i}",
                "source_id": row["id"],
                "scheme": row["scheme"],
                "doc_type": row["doc_type"],
                "title": row["title"],
                "url": row["url"],
                "captured": date,
                "text": part,
            })
        print(f"  {row['id']:<28} {len(text):>7} chars  {len(parts):>3} chunks  ({date})")

    config.INDEX_DIR.mkdir(parents=True, exist_ok=True)
    (config.INDEX_DIR / "chunks.json").write_text(json.dumps(chunks, ensure_ascii=False, indent=1), encoding="utf-8")
    (config.INDEX_DIR / "sources.json").write_text(json.dumps(sources, ensure_ascii=False, indent=1), encoding="utf-8")

    # Sparse index (always available, no API key needed)
    from sklearn.feature_extraction.text import TfidfVectorizer
    docs = [f"{c['title']}\n{c['text']}" for c in chunks]
    vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english", min_df=1)
    mat = vec.fit_transform(docs)
    with open(config.INDEX_DIR / "tfidf.pkl", "wb") as f:
        pickle.dump({"vectorizer": vec, "matrix": mat}, f)

    # Dense index (optional)
    emb_path = config.INDEX_DIR / "embeddings.npy"
    if not args.no_embed and has_api_key():
        import numpy as np
        print(f"Embedding {len(docs)} chunks with {config.EMBED_MODEL} ...")
        emb = embed_texts(docs, task_type="RETRIEVAL_DOCUMENT")
        np.save(emb_path, emb)
    elif emb_path.exists():
        emb_path.unlink()  # stale embeddings would no longer match chunks
        print("No API key: removed stale embeddings; retrieval will use TF-IDF only.")
    else:
        print("No Gemini API key found: built TF-IDF index only.")

    print(f"\nDone: {len(sources)}/{len(rows)} sources, {len(chunks)} chunks -> {config.INDEX_DIR}")


if __name__ == "__main__":
    main()
