import html
import re


_TAG = re.compile(r"<[^>]+>")
_SPACE = re.compile(r"\s+")
_SENTENCE = re.compile(r"(?<=[.!?])\s+")

POSITIVE = {"beats", "gain", "gains", "growth", "rally", "record", "rise", "rises", "surge", "surges"}
NEGATIVE = {"cuts", "decline", "drops", "falls", "loss", "misses", "plunge", "risk", "slump", "warning"}


def clean_text(value: str) -> str:
    return _SPACE.sub(" ", html.unescape(_TAG.sub(" ", value or ""))).strip()


def concise_summary(title: str, description: str, max_words: int = 60) -> str:
    """Create a factual extractive summary without inventing information."""
    description = clean_text(description)
    if not description:
        description = clean_text(title)
    selected: list[str] = []
    for sentence in _SENTENCE.split(description):
        if sentence and sentence.lower().rstrip(".") != title.lower().rstrip("."):
            selected.append(sentence)
        if len(" ".join(selected).split()) >= max_words:
            break
    words = " ".join(selected).split()[:max_words]
    result = " ".join(words).strip()
    if result and result[-1] not in ".!?":
        result += "…"
    return result


def sentiment(text: str) -> str:
    words = set(re.findall(r"[a-z]+", text.lower()))
    score = len(words & POSITIVE) - len(words & NEGATIVE)
    return "positive" if score > 0 else "negative" if score < 0 else "neutral"


def why_it_matters(text: str, tickers: list[str]) -> str:
    lowered = text.lower()
    subject = ", ".join(tickers[:3]) if tickers else "the broader market"
    if any(word in lowered for word in ("earnings", "revenue", "profit", "forecast", "guidance")):
        return f"The update may change earnings expectations and valuation assumptions for {subject}."
    if any(word in lowered for word in ("fed", "interest rate", "inflation", "jobs report", "treasury")):
        return "Macro data can shift interest-rate expectations, affecting equity valuations across sectors."
    if any(word in lowered for word in ("acquire", "acquisition", "merger", "deal")):
        return f"The deal could affect growth, competition, and execution risk for {subject}."
    if any(word in lowered for word in ("lawsuit", "regulator", "antitrust", "sec ")):
        return f"Regulatory developments can create financial and operational uncertainty for {subject}."
    return f"Investors may watch whether this development changes sentiment or expectations for {subject}."

