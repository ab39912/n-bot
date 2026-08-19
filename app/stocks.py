import asyncio
import math
from datetime import datetime, timezone
from typing import Any

import yfinance as yf


def _fetch(symbol: str) -> dict[str, Any]:
    ticker = yf.Ticker(symbol)
    history = ticker.history(period="5d", auto_adjust=True)
    if history.empty:
        raise ValueError(f"No market data found for {symbol}")
    latest = float(history["Close"].iloc[-1])
    previous = float(history["Close"].iloc[-2]) if len(history) > 1 else latest
    change = latest - previous
    # Avoid Yahoo's separate metadata request: price history is faster and more
    # reliable for both US and NSE symbols in a serverless request.
    currency = "INR" if symbol.endswith((".NS", ".BO")) else "USD"
    return {
        "symbol": symbol,
        "name": symbol,
        "price": round(latest, 2),
        "currency": currency,
        "change": round(change, 2),
        "change_percent": round((change / previous * 100) if previous else 0, 2),
        "market_cap": None,
        "sector": None,
        "exchange": None,
        "fifty_two_week_high": None,
        "fifty_two_week_low": None,
        "as_of": datetime.now(timezone.utc).isoformat(),
        "delayed": True,
    }


async def get_stock(symbol: str) -> dict[str, Any]:
    return await asyncio.wait_for(asyncio.to_thread(_fetch, symbol), timeout=15)


def _fetch_watchlist(symbols: list[str]) -> list[dict[str, Any]]:
    frame = yf.download(
        symbols,
        period="1mo",
        interval="1d",
        group_by="ticker",
        auto_adjust=True,
        progress=False,
        threads=True,
        timeout=12,
    )
    results: list[dict[str, Any]] = []
    for symbol in symbols:
        try:
            if getattr(frame.columns, "nlevels", 1) > 1:
                closes = frame[symbol]["Close"].dropna()
            else:
                closes = frame["Close"].dropna()
            if not len(closes):
                continue
            latest = float(closes.iloc[-1])
            previous = float(closes.iloc[-2]) if len(closes) > 1 else latest
            change = latest - previous
            results.append({
                "symbol": symbol,
                "display_symbol": symbol.removesuffix(".NS").removesuffix(".BO"),
                "price": round(latest, 2),
                "change": round(change, 2),
                "change_percent": round(change / previous * 100, 2) if previous else 0,
                "currency": "INR" if symbol.endswith((".NS", ".BO")) else "USD",
                "history": [round(float(value), 2) for value in closes.tolist()],
            })
        except (KeyError, TypeError, ValueError):
            continue
    return results


async def get_watchlist(symbols: list[str]) -> list[dict[str, Any]]:
    return await asyncio.wait_for(asyncio.to_thread(_fetch_watchlist, symbols), timeout=20)


def _fetch_candles(symbol: str, period: str) -> dict[str, Any]:
    frame = yf.Ticker(symbol).history(period=period, interval="1d", auto_adjust=False)
    candles: list[dict[str, Any]] = []
    for timestamp, row in frame.iterrows():
        values = [row.get("Open"), row.get("High"), row.get("Low"), row.get("Close")]
        if any(value is None or not math.isfinite(float(value)) for value in values):
            continue
        candles.append({
            "date": timestamp.date().isoformat(),
            "open": round(float(row["Open"]), 2),
            "high": round(float(row["High"]), 2),
            "low": round(float(row["Low"]), 2),
            "close": round(float(row["Close"]), 2),
            "volume": int(row.get("Volume", 0) or 0),
        })
    if not candles:
        raise ValueError(f"No chart data found for {symbol}")
    return {
        "symbol": symbol,
        "currency": "INR" if symbol.endswith((".NS", ".BO")) else "USD",
        "period": period,
        "candles": candles,
        "delayed": True,
    }


async def get_candles(symbol: str, period: str) -> dict[str, Any]:
    return await asyncio.wait_for(asyncio.to_thread(_fetch_candles, symbol, period), timeout=20)
