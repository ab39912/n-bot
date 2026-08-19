import re
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import Settings
from .movers import MARKET_UNIVERSES, MoversService
from .news import NewsService
from .stocks import get_candles, get_stock, get_watchlist


settings = Settings.from_env()
news_service = NewsService(settings.news_sources, settings.cache_ttl, settings.google_translate_api_key)
movers_service = MoversService()
app = FastAPI(title="N-BOT", version="0.1.0", description="Short, source-linked financial news")

static_dir = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.get("/", include_in_schema=False)
async def home() -> FileResponse:
    return FileResponse(static_dir / "index.html")


@app.get("/api/news")
async def news(
    symbols: str | None = Query(default=None, description="Comma-separated ticker symbols"),
    market: str | None = Query(default=None, pattern="^(india)?$"),
    limit: int = Query(default=40, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    selected = {value.strip().upper() for value in symbols.split(",") if value.strip()} if symbols else None
    articles = (
        await news_service.get_symbol_news(selected, limit, offset)
        if selected
        else await news_service.get_news(None, limit, market, offset)
    )
    return {"articles": articles, "count": len(articles), "source_errors": news_service.errors}


@app.post("/api/news/refresh")
async def refresh_news():
    articles = await news_service.refresh()
    return {"count": len(articles), "source_errors": news_service.errors}


@app.get("/api/stocks/{symbol}")
async def stock(symbol: str):
    symbol = symbol.upper().strip()
    if not re.fullmatch(r"[A-Z][A-Z0-9.-]{0,14}", symbol):
        raise HTTPException(status_code=400, detail="Invalid ticker symbol")
    try:
        return await get_stock(symbol)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Market data unavailable for {symbol}") from exc


@app.get("/api/stocks/{symbol}/candles")
async def candles(symbol: str, period: str = Query(default="3mo", pattern="^(1mo|3mo|6mo|1y)$")):
    symbol = symbol.upper().strip()
    if not re.fullmatch(r"[A-Z][A-Z0-9.-]{0,14}", symbol):
        raise HTTPException(status_code=400, detail="Invalid ticker symbol")
    try:
        return await get_candles(symbol, period)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Chart data unavailable for {symbol}") from exc


@app.get("/api/movers")
async def movers(market: str = Query(default="US", pattern="^(US|IN)$")):
    try:
        return await movers_service.get(market)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Mover data unavailable for {market}") from exc


@app.get("/api/watchlist")
async def watchlist(symbols: str = Query(description="Comma-separated US or Yahoo-format ticker symbols")):
    selected = list(dict.fromkeys(value.strip().upper() for value in symbols.split(",") if value.strip()))
    if not selected or len(selected) > 12 or any(not re.fullmatch(r"[A-Z][A-Z0-9.-]{0,14}", item) for item in selected):
        raise HTTPException(status_code=400, detail="Provide between 1 and 12 valid ticker symbols")
    try:
        return {"stocks": await get_watchlist(selected)}
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Watchlist market data is temporarily unavailable") from exc


@app.get("/api/config")
async def config():
    return {
        "watchlist": settings.default_watchlist,
        "sources": list(settings.news_sources),
        "mover_universes": {market: len(symbols) for market, symbols in MARKET_UNIVERSES.items()},
    }


@app.get("/api/health")
async def health():
    return {"status": "ok"}
