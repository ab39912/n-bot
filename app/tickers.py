import re


# A deliberately small, auditable alias list. Extend this for the target market.
COMPANY_ALIASES: dict[str, tuple[str, ...]] = {
    "AAPL": ("apple", "iphone"),
    "MSFT": ("microsoft", "azure"),
    "GOOGL": ("alphabet", "google"),
    "AMZN": ("amazon", "aws"),
    "NVDA": ("nvidia",),
    "META": ("meta platforms", "facebook", "instagram"),
    "TSLA": ("tesla",),
    "AMD": ("advanced micro devices", "amd"),
    "NFLX": ("netflix",),
    "JPM": ("jpmorgan", "jp morgan"),
    "BAC": ("bank of america",),
    "GS": ("goldman sachs",),
    "V": ("visa",),
    "MA": ("mastercard",),
    "WMT": ("walmart",),
    "DIS": ("walt disney", "disney"),
    "KO": ("coca-cola", "coca cola"),
    "PEP": ("pepsico", "pepsi"),
    "XOM": ("exxon mobil", "exxonmobil"),
    "CVX": ("chevron",),
    "BA": ("boeing",),
    "INTC": ("intel",),
    "ORCL": ("oracle",),
    "CRM": ("salesforce",),
    "UBER": ("uber",),
    "RELIANCE.NS": ("reliance industries",),
    "TCS.NS": ("tata consultancy services", "tcs"),
    "HDFCBANK.NS": ("hdfc bank",),
    "ICICIBANK.NS": ("icici bank",),
    "INFY.NS": ("infosys",),
    "BHARTIARTL.NS": ("bharti airtel", "airtel"),
    "SBIN.NS": ("state bank of india", "sbi"),
    "ITC.NS": ("itc limited", "itc ltd"),
    "TATAMOTORS.NS": ("tata motors",),
    "MARUTI.NS": ("maruti suzuki",),
    "WIPRO.NS": ("wipro",),
}

_CASH_TAG = re.compile(r"\$([A-Z]{1,5})\b")


def extract_tickers(text: str) -> list[str]:
    """Find explicit cash tags and known company aliases without guessing acronyms."""
    found = set(_CASH_TAG.findall(text))
    lowered = text.lower()
    for ticker, aliases in COMPANY_ALIASES.items():
        if any(re.search(rf"\b{re.escape(alias)}\b", lowered) for alias in aliases):
            found.add(ticker)
    return sorted(found)
