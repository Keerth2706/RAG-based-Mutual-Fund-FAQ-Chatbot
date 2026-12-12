# Facts-Only MF Assistant (Groww · HDFC Mutual Fund)

A small RAG chatbot that answers **factual** questions about HDFC Mutual Fund schemes, such as expense ratio, exit load, minimum SIP, ELSS lock-in, riskometer, benchmark, and how to download account or capital-gains statements. It uses only official AMC, AMFI and SEBI pages. Every answer has **exactly one source link** and a *"Last updated from sources"* date. The bot gives **no investment advice**.

> **Facts-only. No investment advice.**

## Scope

| | |
|---|---|
| Product | **Groww** (the assistant is meant for Groww's support and content teams and its retail users) |
| AMC | **HDFC Mutual Fund** |
| Schemes (4) | HDFC Large Cap Fund (large-cap) · HDFC Flexi Cap Fund (flexi-cap) · HDFC Mid Cap Fund (mid-cap) · HDFC ELSS Tax Saver Fund (ELSS) |
| Corpus | 24 official public pages: 12 HDFC MF (scheme pages, KIMs, statement guides, FAQs), 11 AMFI (investor education), 1 SEBI. See [docs/sources.md](docs/sources.md) |

## How it works

```
question ──► guardrails ──► retriever ──► Gemini (grounded, JSON) ──► ≤3 sentences + 1 citation + date
              │  PII?  ─────► refuse, don't store
              │  advice? ───► polite refusal + AMFI education link
              │  returns? ──► refusal + official scheme page/factsheet link
              │  other AMC/scheme? ─► out-of-scope message
              └  detect scheme(s) + fact asked (TER, exit load, min SIP, lock-in, riskometer, benchmark, statement…)
```

- **W1, thinking like a model** ([mf_assistant/guardrails.py](mf_assistant/guardrails.py)): before retrieving anything, the bot decides whether to answer or refuse and identifies the exact fact and scheme being asked about.
- **W2, prompting** ([mf_assistant/assistant.py](mf_assistant/assistant.py)): a strict system prompt (context only, ≤3 sentences, copy numbers exactly, no advice or returns), JSON output naming one supporting passage, and polite refusal templates.
- **W3, RAG** ([mf_assistant/retriever.py](mf_assistant/retriever.py)): hybrid retrieval with TF-IDF plus Gemini embeddings (`gemini-embedding-001`). Scheme-aware boosting means a question about one scheme can never cite another scheme's page. The citation is the URL of the passage the model says supports its answer.
- **Fallback:** without an API key (or if the Gemini call fails), the bot gives an extractive answer instead: it pulls `Label: value` facts from the scheme pages and otherwise picks the best-matching sentences. The app therefore always works, offline included.

## Quick start

Double-click **`Open MF Assistant.bat`** in the project folder. It sets up `.venv` on the first run if needed, then starts the app and opens it in your browser (usually http://localhost:8501, or the next free port). Keep the black window open while you use the app, and close it to stop the app.

## Using the app

- **Welcome screen:** three example questions, or pick a fund and then a topic without typing.
- **Answers:** a status label (answered, not found, or why it was declined), the answer, and a source card with the official link and date.
- **Follow-ups:** after a fund answer, one-tap chips ask the other common questions about that fund.
- **Phones and dark mode** are supported; the theme is in `.streamlit/config.toml`.

## Setup (Windows PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # then paste your Gemini key into .env (free: https://aistudio.google.com/apikey)
python ingest.py            # downloads fetchable sources, chunks, builds TF-IDF (+ embeddings if a key is set)
streamlit run app.py        # opens http://localhost:8501
```

Other commands:

- `python ingest.py --offline` rebuilds the index from the files already in `data/raw` and `data/snapshots`.
- `python scripts/run_samples.py` regenerates [docs/sample_qa.md](docs/sample_qa.md).

### Deploy (prototype link)

1. Push this folder to a GitHub repo. Include `data/` so the app starts without re-downloading anything.
2. On [share.streamlit.io](https://share.streamlit.io), create an app from the repo with `app.py` as the entry point.
3. In the app's **Settings → Secrets**, add `GEMINI_API_KEY = "..."` (see `.streamlit/secrets.toml.example`).
4. Optional: run `python ingest.py` locally with the key and commit `data/index/embeddings.npy` to turn on hybrid retrieval in the deployed app.

## Project layout

```
app.py                      Streamlit UI (welcome line, 3 example questions, disclaimer)
ingest.py                   fetch/extract/chunk/index pipeline
mf_assistant/
  config.py                 scope, models, links, disclaimer
  guardrails.py             PII / advice / performance / scope detection, fact & scheme detection
  retriever.py              hybrid retriever with scheme-aware boosting
  assistant.py              answer engine (Gemini + extractive fallback), refusals, citation
  llm.py                    Gemini client (generation + embeddings)
data/sources.csv            the 24 source URLs (+ how each is loaded)
data/snapshots/             browser-captured text of pages that block scripted downloads
data/raw/                   downloaded PDFs/HTML;  data/index/ built index
docs/sources.md             source list (deliverable)
docs/sample_qa.md           sample Q&A (deliverable)
docs/disclaimer.md          disclaimer snippet (deliverable)
```

## Deliverables checklist

| Deliverable | Where |
|---|---|
| Working prototype | `streamlit run app.py` locally, or the Streamlit Cloud link once deployed |
| Source list (15–25 URLs) | [data/sources.csv](data/sources.csv), [docs/sources.md](docs/sources.md) |
| README (setup, scope, limits) | this file |
| Sample Q&A (5–10 queries) | [docs/sample_qa.md](docs/sample_qa.md) |
| Disclaimer snippet | [docs/disclaimer.md](docs/disclaimer.md) |

## Privacy & safety

- **No PII.** The bot detects PAN, Aadhaar, phone numbers, email addresses, OTPs, folio or account numbers and other long ID numbers. A message containing any of these is rejected before retrieval or any API call, and only a placeholder is kept in the chat history. Nothing is logged or saved to disk.
- **No advice.** "Should I buy/sell", "which is better", "is it good", predictions and portfolio questions all get a polite refusal with an AMFI education link.
- **No performance claims.** Questions about returns, CAGR or performance are never answered or compared. The bot links to the official scheme page or factsheet instead. Performance sections were also removed from the scheme-page snapshots.

## Known limits

- **Snapshot freshness.** HDFC MF and AMFI pages render in JavaScript or block scripted downloads, so their text was captured from a browser on **2026-12-12** into `data/snapshots/`. Values that change, such as TER, NAV and AUM, are only as fresh as that date, which is why every answer shows *Last updated from sources*. To refresh them, re-capture the pages and run `python ingest.py`.
- **Small scope.** The bot covers 4 HDFC schemes and general process facts only. Other AMCs or HDFC schemes get an out-of-scope message.
- **TER shown is for the Direct Plan** (as on the scheme pages). Regular-plan TER is not in the snapshots.
- **Rule-based guardrails** are regex patterns, so unusual phrasings can slip through or be over-refused. The LLM prompt adds a second layer for advice and returns.
- **The extractive fallback** (no API key) gives correct but clunkier answers for open "what is…" questions. Use a Gemini key for the intended experience.
- **Model names.** Generation tries `gemini-3.8-flash`, then `gemini-3.5-flash`, then `gemini-3.5-flash-lite` if a model is busy (503) or out of quota (429). Embeddings use `gemini-embedding-001`. Override with `GEMINI_MODEL`, `GEMINI_FALLBACK_MODEL`, `GEMINI_LAST_MODEL` or `GEMINI_EMBED_MODEL` in `.env`.
- **Free-tier limits.** `gemini-3.8-flash` allows about 20 answers a day; after that the backup models answer. The embedding quota is 100 texts per minute, so `python ingest.py` pauses between batches (about 4-5 minutes for 359 chunks).
- KIM PDFs are long legal documents, and PDF text extraction can garble tables, so scheme pages are preferred for structured facts.
