"""Streamlit UI for the Facts-Only MF Assistant.   Run:  streamlit run app.py"""
import datetime as dt
from urllib.parse import urlparse

import streamlit as st

from mf_assistant import config
from mf_assistant.assistant import Assistant
from mf_assistant.guardrails import analyse, detect_pii

st.set_page_config(
    page_title="Facts-Only MF Assistant",
    page_icon=":material/verified:",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# (icon, short label, question) - the three example questions on the welcome screen
EXAMPLES = [
    (":material/percent:", "Fees", "What is the expense ratio of HDFC Flexi Cap Fund?"),
    (":material/lock_clock:", "Lock-in", "What is the lock-in period of HDFC ELSS Tax Saver Fund?"),
    (":material/download:", "Statements", "How do I download my capital gains statement?"),
]

# chip label -> wording used in the question
TOPICS = {
    "Expense ratio": "expense ratio",
    "Exit load": "exit load",
    "Minimum SIP": "minimum SIP",
    "Lock-in": "lock-in period",
    "Riskometer": "riskometer",
    "Benchmark": "benchmark",
}

# scheme key -> short chip label, e.g. "Flexi Cap"
FUNDS = {k: s["name"].removeprefix("HDFC ").removesuffix(" Fund") for k, s in config.SCHEMES.items()}

# response kind -> (badge label, badge colour, badge icon, link button label)
KINDS = {
    "answer": ("From an official source", "green", ":material/verified:", "View source"),
    "not_found": ("Not found in sources", "gray", ":material/search_off:", "Check the official page"),
    "refusal_advice": ("No investment advice", "orange", ":material/front_hand:", "Learn about investing"),
    "refusal_performance": ("Returns not covered", "orange", ":material/front_hand:", "See official performance"),
    "refusal_pii": ("Personal info not processed", "red", ":material/shield:", "Investor safety"),
    "out_of_scope": ("Outside my scope", "gray", ":material/info:", "Browse HDFC schemes"),
}

# fund key -> (icon, one factual line from the official scheme page)
FUND_CARDS = {
    "large_cap": (":material/domain:", "100 largest companies"),
    "flexi_cap": (":material/shuffle:", "Large, mid and small cap"),
    "elss": (":material/savings:", "3-year lock-in, tax saver"),
    "mid_cap": (":material/trending_flat:", "Mid-sized companies"),
}

CSS = """
<style>
/* sidebar fund links as tappable rows instead of underlined text */
a.fund-link { display: flex; align-items: center; justify-content: space-between; margin-bottom: .55rem;
    padding: .65rem .85rem; border-radius: .9rem; background: rgba(255,255,255,.08);
    border: 1px solid rgba(255,255,255,.12); text-decoration: none !important; color: #ECFDF5 !important;
    transition: background .15s ease, transform .15s ease; }
a.fund-link:hover, a.fund-link:focus-visible { background: rgba(255,255,255,.18); transform: translateX(3px); }
a.fund-link b { display: block; font-size: .95rem; line-height: 1.3; }
a.fund-link small { display: block; font-size: .75rem; opacity: .7; }
a.fund-link i { font-style: normal; font-size: 1.05rem; color: #6EE7B7; }
.block-container { max-width: 52rem; padding-top: 3.5rem; }
.hero { background: linear-gradient(135deg, #064E3B 0%, #047857 55%, #10B981 100%); color: #fff;
    border-radius: 1.4rem; padding: 1.2rem 1.6rem; box-shadow: 0 12px 30px rgba(4,120,87,.25); }
.hero h1 { color: #fff; font-size: 2rem !important; letter-spacing: -0.02em; margin: 0; padding: 0; }
.hero p { margin: .25rem 0 .7rem; opacity: .93; font-size: 1.02rem; }
.hero span { display: inline-block; border-radius: 99px; padding: .25rem .8rem; margin: 0 .4rem .3rem 0;
    font-size: .82rem; background: rgba(255,255,255,.17); }
.hero span.key { background: #fff; color: #065F46; font-weight: 700; }
.st-key-examples button, .st-key-funds button { height: 100%; justify-content: flex-start;
    align-items: flex-start; text-align: left; padding: .9rem 1rem; border-radius: 1rem;
    box-shadow: 0 2px 8px rgba(6,78,59,.07); transition: transform .15s ease, box-shadow .15s ease; }
.st-key-examples button { min-height: 5.6rem; }
.st-key-funds button { min-height: 6.2rem; border-top: 4px solid #10B981; }
.st-key-examples button:hover, .st-key-funds button:hover { transform: translateY(-3px);
    box-shadow: 0 10px 22px rgba(6,78,59,.16); }
.st-key-examples button *, .st-key-funds button * { white-space: normal !important;
    overflow: visible !important; text-overflow: clip !important; }
.st-key-examples button > div, .st-key-funds button > div { justify-content: flex-start; align-items: flex-start; }
.st-key-examples button p, .st-key-funds button p { text-align: left; line-height: 1.45; }
/* chat: your question is a green bubble on the right, the answer is a raised card */
[class*="st-key-user_"] [data-testid="stChatMessage"] { background: #047857; margin-left: auto;
    width: fit-content; max-width: 85%; border-radius: 1.2rem 1.2rem .3rem 1.2rem; padding: .7rem 1.1rem; }
[class*="st-key-user_"] [data-testid="stChatMessage"] p { color: #fff; }
[class*="st-key-user_"] [data-testid="stChatMessage"] > :first-child:not([data-testid="stChatMessageContent"]) { display: none; }
[class*="st-key-bot_"] [data-testid="stChatMessage"] { border: 1px solid rgba(16,185,129,.28);
    border-radius: 1.2rem; padding: 1rem 1.1rem; box-shadow: 0 6px 20px rgba(6,78,59,.08); }
@media (max-width: 640px) {
    .block-container { padding-top: 4rem; padding-bottom: 1rem; }
    .hero { padding: .8rem 1rem; } .hero h1 { font-size: 1.5rem !important; }
    .st-key-examples button, .st-key-funds button { min-height: 0; }
    .st-key-funds [data-testid="stHorizontalBlock"] { flex-direction: row; flex-wrap: wrap; gap: .5rem; }
    .st-key-funds [data-testid="stColumn"] { min-width: calc(50% - .5rem); flex: 1 1 calc(50% - .5rem); }
    .st-key-funds button { min-height: 0; padding: .45rem .6rem; }
    .st-key-examples button { padding: .4rem .7rem; }
    .st-key-examples button p, .st-key-funds button p { font-size: .8rem; line-height: 1.3; }
    .st-key-examples [data-testid="stVerticalBlock"], .st-key-examples [data-testid="stHorizontalBlock"] { gap: .4rem; }
    .block-container [data-testid="stVerticalBlock"] { gap: .55rem; }
    .block-container h5 { padding: .2rem 0 .7rem; font-size: .95rem; }
    .hero p { font-size: .88rem; } .hero span { font-size: .72rem; }
}
</style>
"""


@st.cache_resource(show_spinner="Loading official sources…")
def get_assistant() -> Assistant:
    return Assistant()


def ask(question: str) -> None:
    """Button callback: queue a question for this run."""
    st.session_state.pending = question


def ask_from_chips() -> None:
    fund, topic = st.session_state.get("fund"), st.session_state.get("topic")
    if fund and topic:
        ask(f"What is the {TOPICS[topic]} of {config.SCHEMES[fund]['name']}?")
        st.session_state.topic = None


def pick_fund(key: str) -> None:
    st.session_state.fund = key


def new_chat() -> None:
    st.session_state.messages = []
    st.session_state.fund = st.session_state.topic = None


def pretty_date(iso: str) -> str:
    try:
        return dt.date.fromisoformat(iso).strftime("%d %b %Y").lstrip("0")
    except ValueError:
        return iso


def render_answer(m: dict) -> None:
    label, colour, icon, link_label = KINDS.get(m["kind"], KINDS["not_found"])
    st.badge(label, color=colour, icon=icon)
    st.markdown(m["content"])
    with st.container(border=True):
        st.markdown(f"**{m['title']}**")
        site = urlparse(m["url"]).netloc.removeprefix("www.")
        meta = f":material/public: {site}"
        if m["updated"]:
            meta += f"  ·  Last updated from sources: {pretty_date(m['updated'])}"
        st.caption(meta)
        st.link_button(link_label, m["url"], icon=":material/open_in_new:")


def render_followups(m: dict) -> None:
    """After an answer about a fund, offer the other common questions as one-tap chips."""
    if m["kind"] not in ("answer", "not_found") or not m.get("scheme"):
        return
    name = config.SCHEMES[m["scheme"]]["name"]
    st.caption(f"More about {name}")
    with st.container(horizontal=True, gap="small"):
        for topic, wording in TOPICS.items():
            if wording.lower() not in m["question"].lower():
                st.button(topic, key=f"follow_{topic}", on_click=ask,
                          args=(f"What is the {wording} of {name}?",))


if "messages" not in st.session_state:
    st.session_state.messages = []

st.html(CSS)
st.logo(str(config.ROOT / "assets" / "logo.svg"), size="large",  # logo + title, top left
        icon_image=str(config.ROOT / "assets" / "logo_mark.svg"))  # mark only when the sidebar is closed
assistant = get_assistant()

typed = st.chat_input("Ask about fees, SIP, lock-in…")
question = typed or st.session_state.pop("pending", None)
messages = st.session_state.messages

# ---------------------------------------------------------------- sidebar: reference info only
with st.sidebar:
    st.subheader("What I cover")
    st.markdown(
        "".join(
            f'<a class="fund-link" href="{scheme["page"]}" target="_blank" rel="noopener">'
            f"<span><b>{FUNDS[key]}</b><small>Official scheme page</small></span><i>&#8599;</i></a>"
            for key, scheme in config.SCHEMES.items()
        ),
        unsafe_allow_html=True,
    )
    st.caption(f"Answers come from {len(assistant.retriever.sources)} official HDFC Mutual Fund, AMFI and SEBI pages.")
    st.divider()
    st.caption("Mutual fund investments are subject to market risks; read all scheme-related documents carefully.")
    st.divider()
    st.subheader("Your privacy")
    st.caption(
        "Don't enter PAN, Aadhaar, account or folio numbers, OTPs, email or phone numbers. "
        "Messages containing them are not processed or stored."
    )

# ---------------------------------------------------------------- header
if messages or question:
    with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
        st.markdown("#### MF Facts Assistant", width="content")
        st.button("New chat", icon=":material/edit_square:", on_click=new_chat)
    st.badge("Facts-only. No investment advice.", icon=":material/gavel:", color="green")

# ---------------------------------------------------------------- welcome screen
welcome = st.empty()  # a placeholder, so this screen disappears as soon as a question is asked
if not messages and not question:
    with welcome.container():
        st.html(
            f'<div class="hero"><h1>MF Facts Assistant</h1>'
            f"<p>Hi! Ask me a factual question about {config.AMC} schemes. I cite every answer.</p>"
            f'<span class="key">Facts-only. No investment advice.</span><span>{len(FUNDS)} funds</span>'
            f"<span>{len(assistant.retriever.sources)} official sources</span></div>"
        )
        st.markdown("##### Choose a fund")
        with st.container(key="funds"):
            for col, (key, (icon, line)) in zip(st.columns(len(FUND_CARDS)), FUND_CARDS.items()):
                col.button(f"**{FUNDS[key]}**  \n{line}", icon=icon, key=f"card_{key}", on_click=pick_fund,
                           args=(key,), width="stretch",
                           type="primary" if st.session_state.get("fund") == key else "secondary")
        if st.session_state.get("fund"):  # topics appear once a fund is chosen
            st.pills(f"What do you want to know about {FUNDS[st.session_state.fund]}?", list(TOPICS),
                     key="topic", on_change=ask_from_chips)
        st.markdown("##### Or try a question")
        with st.container(key="examples"):
            for col, (icon, label, text) in zip(st.columns(len(EXAMPLES)), EXAMPLES):
                col.button(f"**{label}**  \n{text}", icon=icon, key=f"ex_{label}",
                           on_click=ask, args=(text,), width="stretch")

# ---------------------------------------------------------------- conversation
if question:
    # Never keep PII in the session: store a placeholder instead of the user's text.
    has_pii = bool(detect_pii(question))
    messages.append({"role": "user", "content": "_Message hidden: it contained personal information_"
                     if has_pii else question})

for i, m in enumerate(messages):
    avatar = ":material/person:" if m["role"] == "user" else ":material/verified:"
    prefix = "user" if m["role"] == "user" else "bot"
    with st.container(key=f"{prefix}_{i}"), st.chat_message(m["role"], avatar=avatar):
        if m["role"] == "user":
            st.markdown(m["content"])
        else:
            render_answer(m)
    if m["role"] == "assistant" and i == len(messages) - 1 and not question:
        render_followups(m)

if question:
    with st.chat_message("assistant", avatar=":material/verified:"):
        with st.spinner("Checking official sources…"):
            resp = assistant.ask(question)
    schemes = [] if has_pii else analyse(question).schemes
    messages.append({
        "role": "assistant",
        "kind": resp.kind,
        "content": resp.answer,
        "title": resp.citation_title,
        "url": resp.citation_url,
        "updated": resp.last_updated,
        "scheme": schemes[0] if len(schemes) == 1 else None,
        "question": "" if has_pii else question,
    })
    st.rerun()

if messages:
    st.caption("Mutual fund investments are subject to market risks; read all scheme-related documents carefully.")
