"""Thin wrapper around the Gemini API (google-genai SDK)."""
from __future__ import annotations

import json

import numpy as np

from . import config

_client = None


def has_api_key() -> bool:
    return bool(config.api_key())


def client():
    global _client
    if _client is None:
        from google import genai

        _client = genai.Client(api_key=config.api_key())
    return _client


def embed_texts(texts: list[str], task_type: str = "RETRIEVAL_DOCUMENT") -> np.ndarray:
    from google.genai import types

    import time

    from google.genai import errors

    # Free tier: 100 embedded texts per minute -> batches of 90 with a pause between them.
    batch = 90
    out = []
    for n, i in enumerate(range(0, len(texts), batch)):
        if n:
            time.sleep(62)
        for attempt in range(5):
            try:
                resp = client().models.embed_content(
                    model=config.EMBED_MODEL,
                    contents=texts[i : i + batch],
                    config=types.EmbedContentConfig(task_type=task_type, output_dimensionality=config.EMBED_DIM),
                )
                break
            except errors.ClientError as e:
                if e.code != 429 or attempt == 4:
                    raise
                time.sleep(65)  # rate limited: wait for the quota window to reset
        out.extend(e.values for e in resp.embeddings)
        if len(texts) > batch:
            print(f"  embedded {min(i + batch, len(texts))}/{len(texts)}", flush=True)
    arr = np.asarray(out, dtype=np.float32)
    return arr / (np.linalg.norm(arr, axis=1, keepdims=True) + 1e-9)


def generate_json(system: str, prompt: str) -> dict:
    from google.genai import errors, types

    # Someone is waiting on screen: no pauses, just move to the next model when one is busy or out of quota.
    models = [config.GEN_MODEL, config.GEN_FALLBACK_MODEL, config.GEN_LAST_MODEL]
    for attempt, model in enumerate(models):
        try:
            resp = client().models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    temperature=0.0,
                    response_mime_type="application/json",
                    http_options=types.HttpOptions(
                        timeout=10_000, retry_options=types.HttpRetryOptions(attempts=1)
                    ),
                ),
            )
            return json.loads(resp.text)
        except errors.APIError as e:
            if e.code not in (429, 500, 503, 504) or attempt == len(models) - 1:
                raise
        except Exception as e:  # a slow model counts as busy; anything else is a real error
            if "timeout" not in type(e).__name__.lower() or attempt == len(models) - 1:
                raise
