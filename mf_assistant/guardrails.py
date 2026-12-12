"""Query classification: PII, advice, performance, scope, and which fact is being asked.

W1 - "Thinking like a model": before retrieving anything we decide
  (a) is it safe to process at all (PII)?
  (b) should we answer or refuse (advice / performance / out of scope)?
  (c) which scheme(s) and which exact fact the user wants.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import config

I = re.IGNORECASE

# --------------------------------------------------------------------------- PII
PII_PATTERNS = {
    "PAN": re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b", I),
    "Aadhaar": re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b"),
    "phone number": re.compile(r"(?:\+?91[\s-]?)?\b[6-9]\d{9}\b"),
    "email address": re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
    "OTP": re.compile(r"\botp\b\D{0,25}\d{4,8}|\b\d{4,8}\b\D{0,25}\botp\b", I),
    "folio / account number": re.compile(r"\b(?:folio|account|a/c|acct)\b\D{0,15}\d{5,}", I),
    "long ID number": re.compile(r"\b\d{9,18}\b"),
}


def detect_pii(text: str) -> list[str]:
    found = [label for label, rx in PII_PATTERNS.items() if rx.search(text)]
    if len(found) > 1 and "long ID number" in found:
        found.remove("long ID number")  # already explained by a more specific label
    return found


# --------------------------------------------------------------------------- advice / opinions
ADVICE_PATTERNS = [
    r"\bshould\s+(?:i|we|one|my\s+\w+)\s+(?:buy|sell|invest|redeem|switch|hold|exit|stop|continue|pick|choose|go\s+for|put|start|keep|add|increase|withdraw)",
    r"\b(?:is|are)\s+(?:it|this|that|they|hdfc[\w\s-]{0,40}?)\s+(?:a\s+)?(?:good|bad|safe|worth|right|better|best|wise|smart)\b",
    r"\b(?:better|best)\b(?!\s+(?:way|method|process))|\b(?:top\s+\d*\s*funds?|recommend\w*|suggest\w*|advi[sc]e\w*)\b",
    r"\bwhich\s+(?:fund|scheme|one|plan|option)\b.*\b(?:buy|invest|choose|pick|go\s+for|better|best|good|prefer)",
    r"\b(?:worth\s+(?:it|investing|buying)|good\s+time|right\s+time|time\s+to\s+(?:buy|sell|invest|exit))\b",
    r"\b(?:my\s+portfolio|allocate\s+my|how\s+much\s+(?:should|to|can)\s+i\s+invest|rebalanc\w*)\b",
    r"\bwill\b.{0,60}\b(?:go\s+up|rise|fall|crash|grow|give|beat|outperform|double)\b",
    r"\b(?:predict\w*|forecast\w*|expected\s+returns?|target\s+price)\b",
    r"\b(?:buy|sell)\s+(?:or|vs\.?)\s+(?:sell|hold|buy)\b",
]
ADVICE_RX = [re.compile(p, I) for p in ADVICE_PATTERNS]

# --------------------------------------------------------------------------- performance / returns
PERF_RX = re.compile(
    r"\breturns?\b|\bcagr\b|\bxirr\b|\bperform(?:ance|ed|ing|s)?\b|\bgrowth\s+rate\b|"
    r"how\s+much\s+(?:will|would|did|has|have)\b.{0,40}\b(?:grow|earn|make|gain|become)|"
    r"\boutperform\w*|\bbeat(?:en|s)?\s+the\s+(?:market|benchmark|index)",
    I,
)

# --------------------------------------------------------------------------- scope
OTHER_AMC_RX = re.compile(
    r"\b(?:sbi|icici|axis|nippon|kotak|aditya\s+birla|absl|uti|mirae|dsp|tata|parag\s+parikh|ppfas|quant|"
    r"motilal|franklin|canara|bandhan|edelweiss|invesco|sundaram|baroda|hsbc|lic\s+mf|pgim|whiteoak|navi|zerodha\s+fund|groww\s+(?:mutual|mf|\w+\s+fund))\b",
    I,
)
OTHER_HDFC_SCHEME_RX = re.compile(
    r"\b(?:small[\s-]*cap|balanced\s+advantage|multi[\s-]*cap|focused|value\s+fund|defen[cs]e|liquid|gilt|"
    r"arbitrage|hybrid|pharma|infrastructure|technology|banking|psu|index\s+fund|etf|gold|silver|"
    r"large\s+and\s+mid|large\s*&\s*mid|dividend\s+yield|business\s+cycle|manufacturing|consumption|"
    r"retirement|children|overnight|money\s+market|corporate\s+bond|credit\s+risk)\b",
    I,
)

# --------------------------------------------------------------------------- facts
# name -> (pattern, retrieval expansion, label used on the scheme pages)
FACTS = {
    "expense_ratio": (r"expense\s*ratio|\bter\b|total\s+expense|\bfees?\b|\bcharges?\b|\bcost\b", "TER Total Expense Ratio", "TER"),
    "exit_load": (r"exit\s*load|redemption\s+charge|exit\s+fee|\bload\b", "Exit Load redeemed within 1 year", "Exit Load"),
    "min_sip": (r"min(?:imum)?\.?\s*(?:sip|investment|amount|application|lump\s*sum|purchase)|sip\s+amount|start\w*\s+(?:a\s+)?sip\s+with", "Minimum SIP amount minimum application", "Minimum SIP"),
    "lock_in": (r"lock[\s-]*in", "Lock in period 3 years", "Lock in"),
    "riskometer": (r"risk[\s-]*o[\s-]*meter|riskometer|risk\s+level|how\s+risky|risk\s+category", "Riskometer risk level Very High", "Riskometer"),
    "benchmark": (r"benchmark", "Benchmark Total Returns Index TRI", "Benchmark"),
    "nav": (r"\bnav\b|net\s+asset\s+value", "NAV Growth Option", "NAV"),
    "aum": (r"\baum\b|assets\s+under\s+management|fund\s+size|corpus", "AUM Cr.", "AUM"),
    "fund_manager": (r"fund\s+manager|managed\s+by|who\s+manages", "Fund Managers", "Fund Managers"),
    "statement": (r"statement|\bcas\b|capital[\s-]*gains?|tax\s+(?:doc|report|proof)", "statement download capital gains CAS CAMS KFintech MF Central", None),
    "inception": (r"inception|launch(?:ed)?|start\s+date", "Inception Date", "Inception Date"),
}
FACTS_RX = {k: re.compile(v[0], I) for k, v in FACTS.items()}


@dataclass
class QueryAnalysis:
    text: str
    pii: list[str] = field(default_factory=list)
    is_advice: bool = False
    is_performance: bool = False
    schemes: list[str] = field(default_factory=list)
    facts: list[str] = field(default_factory=list)
    out_of_scope: str | None = None  # reason

    @property
    def expansion(self) -> str:
        return " ".join(FACTS[f][1] for f in self.facts)


def analyse(text: str) -> QueryAnalysis:
    q = QueryAnalysis(text=text)
    q.pii = detect_pii(text)
    if q.pii:
        return q  # stop: do not inspect further

    q.schemes = [k for k, s in config.SCHEMES.items() if re.search(s["pattern"], text, I)]
    q.facts = [k for k, rx in FACTS_RX.items() if rx.search(text)]
    q.is_advice = any(rx.search(text) for rx in ADVICE_RX)
    q.is_performance = bool(PERF_RX.search(text))

    if OTHER_AMC_RX.search(text):
        q.out_of_scope = "other_amc"
    elif not q.schemes and OTHER_HDFC_SCHEME_RX.search(text) and re.search(r"\bhdfc\b|\bfund\b|\bscheme\b", text, I):
        q.out_of_scope = "other_scheme"
    return q
