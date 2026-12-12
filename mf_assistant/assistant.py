"""The facts-only answer engine: guardrails -> retrieval -> grounded answer with one citation."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from . import config
from .guardrails import FACTS, QueryAnalysis, analyse
from .llm import generate_json, has_api_key
from .retriever import Hit, Retriever

MAX_SENTENCES = 3

SYSTEM_PROMPT = f"""You are the "Facts-Only MF Assistant" used by {config.PRODUCT} support. You answer factual
questions about these {config.AMC} schemes: HDFC Large Cap Fund, HDFC Flexi Cap Fund, HDFC Mid Cap Fund and
HDFC ELSS Tax Saver Fund, plus general mutual-fund process facts (statements, riskometer, expense ratio, lock-in).

Rules:
1. Use ONLY the numbered context passages. Never use outside knowledge, never guess.
2. Identify the exact fact asked (e.g. expense ratio, exit load, minimum SIP, lock-in, riskometer, benchmark,
   how to download a statement) and answer it directly in the first sentence.
3. At most 3 short sentences. Plain text, no bullet points, no markdown, no URLs in the answer.
4. Copy numbers, percentages, dates and names exactly as written in the passage. When giving a TER, say it is
   for the Direct Plan (as shown on the scheme page).
5. No advice or opinions: never say whether to buy/sell/hold, never call a fund good/bad/suitable, never
   compare or mention returns or performance.
6. If the passages do not contain the answer, set "found" to false and leave "answer" empty.
7. Pick the ONE passage id that best supports your answer as "source".

Respond with JSON only: {{"answer": "<=3 sentences", "source": "S1", "found": true}}"""


@dataclass
class Response:
    kind: str  # answer | not_found | refusal_advice | refusal_performance | refusal_pii | out_of_scope | error
    answer: str
    citation_title: str
    citation_url: str
    last_updated: str | None
    mode: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    def as_markdown(self) -> str:
        md = f"{self.answer}\n\n**Source:** [{self.citation_title}]({self.citation_url})"
        if self.last_updated:
            md += f"\n\n_Last updated from sources: {self.last_updated}_"
        return md


# --------------------------------------------------------------------------- helpers
_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z(\"'])")
_ABBREV_END = re.compile(r"\b(?:Rs|Mr|Mrs|Ms|Dr|No|vs|e\.g|i\.e|approx|Cr|Ltd|Pvt|Sec)\.$", re.I)


def sentences(text: str) -> list[str]:
    parts, out = _SENT_SPLIT.split(text.strip()), []
    for p in parts:
        if out and _ABBREV_END.search(out[-1]):
            out[-1] += " " + p  # don't split after "Rs." / "Mr." etc.
        else:
            out.append(p)
    return [s.strip() for s in out if s.strip()]


def limit_sentences(text: str, n: int = MAX_SENTENCES) -> str:
    return " ".join(sentences(text)[:n])


def scheme_name(key: str) -> str:
    return config.SCHEMES[key]["name"]


# --------------------------------------------------------------------------- engine
class Assistant:
    def __init__(self) -> None:
        self.retriever = Retriever()
        self.use_llm = has_api_key()

    @property
    def mode(self) -> str:
        gen = f"Gemini ({config.GEN_MODEL})" if self.use_llm else "extractive (no API key)"
        return f"retrieval: {self.retriever.mode} | generation: {gen}"

    def _last_updated(self, source_id: str | None = None) -> str:
        if source_id and source_id in self.retriever.sources:
            return self.retriever.sources[source_id]["captured"]
        return max(s["captured"] for s in self.retriever.sources.values())

    # ---- refusals --------------------------------------------------------
    def _refuse_pii(self, q: QueryAnalysis) -> Response:
        kinds = ", ".join(q.pii)
        return Response(
            "refusal_pii",
            f"Your message seems to contain personal information ({kinds}), so I did not process or store it. "
            "Please never share PAN, Aadhaar, account/folio numbers, OTPs, email IDs or phone numbers here. "
            "Ask your question again without those details.",
            "SEBI Investor Portal - investor awareness",
            "https://investor.sebi.gov.in/",
            None,
            self.mode,
        )

    def _refuse_advice(self, q: QueryAnalysis) -> Response:
        return Response(
            "refusal_advice",
            "I can only share facts from official sources, so I can't tell you whether to buy, sell or choose a fund. "
            "I'm happy to answer factual questions such as a scheme's expense ratio, exit load, minimum SIP, lock-in, "
            "riskometer or benchmark. For help deciding, please consult a SEBI-registered investment adviser; "
            "AMFI's investor education pages are linked below.",
            "AMFI Investor Corner (investor education)",
            config.EDU_LINK,
            self._last_updated(),
            self.mode,
        )

    def _refuse_performance(self, q: QueryAnalysis) -> Response:
        if q.schemes:
            key = q.schemes[0]
            title, url = f"{scheme_name(key)} - official scheme page (performance section)", config.SCHEMES[key]["page"]
        else:
            title, url = "HDFC Mutual Fund - all schemes (official pages)", config.ALL_SCHEMES_LINK
        return Response(
            "refusal_performance",
            "I don't compute, compare or quote returns or performance. "
            "Please see the official scheme page and factsheet linked below for the latest performance data, "
            "and remember that past performance may or may not be sustained in future.",
            title,
            url,
            self._last_updated(),
            self.mode,
        )

    def _out_of_scope(self, q: QueryAnalysis) -> Response:
        names = ", ".join(s["name"] for s in config.SCHEMES.values())
        what = "other fund houses" if q.out_of_scope == "other_amc" else "that HDFC scheme"
        return Response(
            "out_of_scope",
            f"I only cover {names}, so I don't have verified sources for {what}. "
            "Please check the fund house's official website or AMFI for that scheme.",
            "HDFC Mutual Fund - all schemes",
            config.ALL_SCHEMES_LINK,
            self._last_updated(),
            self.mode,
        )

    def _not_found(self, hits: list[Hit]) -> Response:
        c = hits[0].chunk if hits else None
        return Response(
            "not_found",
            "I couldn't find that fact in my official sources. "
            "The closest official page is linked below; you can verify the details there.",
            c["title"] if c else "AMFI Investor Corner",
            c["url"] if c else config.EDU_LINK,
            c["captured"] if c else self._last_updated(),
            self.mode,
        )

    # ---- answering -------------------------------------------------------
    def _answer_llm(self, q: QueryAnalysis, hits: list[Hit]) -> Response | None:
        ctx = "\n\n".join(f"[S{i+1}] ({h.chunk['title']})\n{h.chunk['text']}" for i, h in enumerate(hits))
        prompt = f"Context passages:\n{ctx}\n\nQuestion: {q.text}"
        try:
            out = generate_json(SYSTEM_PROMPT, prompt)
        except Exception as e:  # network/quota/model errors -> extractive fallback
            print(f"[llm] falling back to extractive answer: {e}")
            return None
        if not out.get("found") or not str(out.get("answer", "")).strip():
            return self._not_found(hits)
        m = re.search(r"\d+", str(out.get("source", "S1")))
        idx = int(m.group()) - 1 if m else 0
        chunk = hits[idx if 0 <= idx < len(hits) else 0].chunk
        answer = re.sub(r"https?://\S+", "", str(out["answer"])).strip()
        return Response("answer", limit_sentences(answer), chunk["title"], chunk["url"], chunk["captured"], self.mode)

    def _answer_extractive(self, q: QueryAnalysis, hits: list[Hit]) -> Response:
        """No-LLM fallback: structured 'Label: value' lines from scheme pages, else best-overlap sentences."""
        # 1) Structured facts for a named scheme -> exact line from the scheme page
        if q.schemes and q.facts:
            parts, chunk = [], None
            for key in q.schemes:
                page = next((h.chunk for h in hits if h.chunk["scheme"] == key and h.chunk["doc_type"] == "scheme_page"), None)
                page_text = "\n".join(
                    c["text"] for c in self.retriever.chunks if c["scheme"] == key and c["doc_type"] == "scheme_page"
                )
                for f in q.facts:
                    label = FACTS[f][2]
                    if not label:
                        continue
                    if f == "exit_load":
                        # match whole sentences: chunks overlap, so a heading can be followed by a cut-off line
                        m = re.search(r"^(In respect of each purchase.+)\n(No Exit Load is payable.+)$", page_text, re.M)
                        nil = re.search(r"^Exit Load[^\n]*:[ \t]*(NIL[^\n]*)$", page_text, re.M)
                        val = " ".join(m.groups()) if m else (nil.group(1) if nil else None)
                    else:
                        m = re.search(rf"^{re.escape(label)}[^\n:]*:\s*(.+)$", page_text, re.M)
                        val = m.group(1).strip() if m else None
                    if val:
                        nice = label if label != "TER" else "TER (Direct Plan)"
                        parts.append(f"{scheme_name(key)} - {nice}: {val.rstrip('.')}.")
                        chunk = chunk or page or next(c for c in self.retriever.chunks if c["scheme"] == key and c["doc_type"] == "scheme_page")
            if parts and chunk:
                return Response("answer", limit_sentences(" ".join(parts)), chunk["title"], chunk["url"], chunk["captured"], self.mode)

        # 2) Generic: sentences with the highest word overlap with the query
        qwords = {w for w in re.findall(r"[a-z0-9]+", (q.text + " " + q.expansion).lower()) if len(w) > 2}
        best_chunk, best = hits[0].chunk, []
        for rank, h in enumerate(hits[:3]):
            cands = []
            for pos, line in enumerate(h.chunk["text"].split("\n")):
                for s in sentences(line):
                    # skip headings / menu fragments: real sentences are long and end with punctuation
                    if len(s) < 40 or not re.search(r"[.!?:]$", s):
                        continue
                    words = set(re.findall(r"[a-z0-9]+", s.lower()))
                    ov = len(words & qwords) / (len(qwords) ** 0.5 + 1)
                    cands.append((ov + h.score * 0.3 - 0.1 * rank - 0.01 * pos, s))
            cands.sort(reverse=True)
            if cands and (not best or cands[0][0] > best[0][0]):
                best, best_chunk = cands, h.chunk
        if not best or best[0][0] < 0.3:
            return self._not_found(hits)
        text = " ".join(s for _, s in best[:2])
        return Response("answer", limit_sentences(text), best_chunk["title"], best_chunk["url"], best_chunk["captured"], self.mode)

    def ask(self, text: str) -> Response:
        text = (text or "").strip()
        q = analyse(text)
        if q.pii:
            return self._refuse_pii(q)
        if q.is_advice:
            return self._refuse_advice(q)
        if q.is_performance:
            return self._refuse_performance(q)
        if q.out_of_scope:
            return self._out_of_scope(q)

        hits = self.retriever.search(q)
        if not hits:
            return self._not_found(hits)
        if self.use_llm:
            r = self._answer_llm(q, hits)
            if r is not None:
                return r
        return self._answer_extractive(q, hits)
