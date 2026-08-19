import asyncio
import time
from typing import Any

import yfinance as yf


# Movers are ranked within these liquid large-cap universes, not the full exchange.
MARKET_UNIVERSES = {
    "US": {
        "AAPL": "Apple", "MSFT": "Microsoft", "NVDA": "NVIDIA", "AMZN": "Amazon",
        "META": "Meta", "GOOGL": "Alphabet", "TSLA": "Tesla", "AMD": "AMD",
        "AVGO": "Broadcom", "JPM": "JPMorgan", "BAC": "Bank of America", "GS": "Goldman Sachs",
        "XOM": "Exxon Mobil", "CVX": "Chevron", "WMT": "Walmart", "LLY": "Eli Lilly",
        "UNH": "UnitedHealth", "V": "Visa", "MA": "Mastercard", "NFLX": "Netflix",
    },
    "IN": {
        "RELIANCE.NS": "Reliance", "TCS.NS": "TCS", "HDFCBANK.NS": "HDFC Bank",
        "ICICIBANK.NS": "ICICI Bank", "INFY.NS": "Infosys", "BHARTIARTL.NS": "Bharti Airtel",
        "SBIN.NS": "SBI", "ITC.NS": "ITC", "LT.NS": "Larsen & Toubro",
        "HINDUNILVR.NS": "Hindustan Unilever", "BAJFINANCE.NS": "Bajaj Finance",
        "MARUTI.NS": "Maruti Suzuki", "SUNPHARMA.NS": "Sun Pharma",
        "WIPRO.NS": "Wipro", "AXISBANK.NS": "Axis Bank", "KOTAKBANK.NS": "Kotak Bank",
        "M&M.NS": "Mahindra & Mahindra", "NTPC.NS": "NTPC", "ONGC.NS": "ONGC",
        "TITAN.NS": "Titan",
    },
}


def rank_movers(rows: list[dict[str, Any]], count: int = 5) -> dict[str, list[dict[str, Any]]]:
    valid = [row for row in rows if row.get("change_percent") is not None]
    ordered = sorted(valid, key=lambda row: row["change_percent"], reverse=True)
    return {"gainers": ordered[:count], "losers": list(reversed(ordered[-count:]))}


def _download_market(market: str) -> dict[str, Any]:
    universe = MARKET_UNIVERSES[market]
    symbols = list(universe)
    frame = yf.download(
        symbols,
        period="5d",
        interval="1d",
        group_by="ticker",
        auto_adjust=True,
        progress=False,
        threads=True,
        timeout=12,
    )
    rows: list[dict[str, Any]] = []
    for symbol, name in universe.items():
        try:
            closes = frame[symbol]["Close"].dropna()
            if len(closes) < 2:
                continue
            previous, latest = float(closes.iloc[-2]), float(closes.iloc[-1])
            change = latest - previous
            rows.append({
                "symbol": symbol,
                "display_symbol": symbol.removesuffix(".NS"),
                "name": name,
                "price": round(latest, 2),
                "change": round(change, 2),
                "change_percent": round(change / previous * 100, 2) if previous else 0,
                "currency": "INR" if market == "IN" else "USD",
            })
        except (KeyError, TypeError, ValueError):
            continue
    return {"market": market, "universe_size": len(universe), **rank_movers(rows)}


class MoversService:
    def __init__(self, ttl: int = 300) -> None:
        self.ttl = ttl
        self._cache: dict[str, tuple[float, dict[str, Any]]] = {}

    async def get(self, market: str) -> dict[str, Any]:
        cached = self._cache.get(market)
        if cached and time.monotonic() - cached[0] < self.ttl:
            return cached[1]
        result = await asyncio.wait_for(asyncio.to_thread(_download_market, market), timeout=20)
        self._cache[market] = (time.monotonic(), result)
        return result
