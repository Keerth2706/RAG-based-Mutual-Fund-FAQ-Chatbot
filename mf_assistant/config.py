"""Central configuration: paths, models, scope."""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # optional
    pass

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
SOURCES_CSV = DATA_DIR / "sources.csv"
SNAPSHOT_DIR = DATA_DIR / "snapshots"
RAW_DIR = DATA_DIR / "raw"
INDEX_DIR = DATA_DIR / "index"

# Gemini models (override in .env if Google renames/retires them)
GEN_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
GEN_FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash")
GEN_LAST_MODEL = os.getenv("GEMINI_LAST_MODEL", "gemini-3.5-flash-lite")
EMBED_MODEL = os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-001")
EMBED_DIM = int(os.getenv("GEMINI_EMBED_DIM", "768"))

PRODUCT = "Groww"
AMC = "HDFC Mutual Fund"

# Schemes in scope. Patterns are matched case-insensitively against the question.
SCHEMES = {
    "large_cap": {
        "name": "HDFC Large Cap Fund",
        "pattern": r"large[\s-]*cap|top\s*100",
        "page": "https://www.hdfcfund.com/explore/mutual-funds/hdfc-large-cap-fund/direct",
    },
    "flexi_cap": {
        "name": "HDFC Flexi Cap Fund",
        "pattern": r"flexi[\s-]*cap|\bflexi\b",
        "page": "https://www.hdfcfund.com/explore/mutual-funds/hdfc-flexi-cap-fund/direct",
    },
    "elss": {
        "name": "HDFC ELSS Tax Saver Fund",
        "pattern": r"\belss\b|tax[\s-]*saver|tax[\s-]*saving|80\s*c\b",
        "page": "https://www.hdfcfund.com/explore/mutual-funds/hdfc-elss-tax-saver-fund/direct",
    },
    "mid_cap": {
        "name": "HDFC Mid Cap Fund",
        "pattern": r"mid[\s-]*cap",
        "page": "https://www.hdfcfund.com/explore/mutual-funds/hdfc-mid-cap-fund/direct",
    },
}

# Links used in refusals
EDU_LINK = "https://www.amfiindia.com/investor"  # AMFI Investor Corner (investor education)
ALL_SCHEMES_LINK = "https://www.hdfcfund.com/explore/mutual-funds"

DISCLAIMER = (
    "Facts-only. No investment advice. Answers come only from official HDFC Mutual Fund, "
    "AMFI and SEBI public pages; please verify details in the linked source before acting."
)


def api_key() -> str | None:
    key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if key:
        return key
    try:  # Streamlit Community Cloud secrets
        import streamlit as st

        return st.secrets.get("GEMINI_API_KEY") or st.secrets.get("GOOGLE_API_KEY")
    except Exception:
        return None
