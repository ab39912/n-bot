import time

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.language import filter_english_articles, is_english_script
from app.news import NewsService, parse_feed
from app.movers import rank_movers
from app.summarizer import concise_summary, sentiment
from app.tickers import extract_tickers


RSS = """<?xml version="1.0"?><rss><channel><item>
<title>Apple earnings beat expectations as revenue rises</title>
<description><![CDATA[Apple reported quarterly results above forecasts. Management also raised its outlook.]]></description>
<link>https://example.com/apple-results</link><pubDate>Wed, 13 Aug 2025 14:00:00 GMT</pubDate>
</item></channel></rss>"""


def test_ticker_aliases_and_cash_tags():
    assert extract_tickers("Nvidia competes with $AMD while Apple launches a product") == ["AAPL", "AMD", "NVDA"]


def test_summary_is_bounded():
    result = concise_summary("Different title", " ".join(["word"] * 100), max_words=20)
    assert len(result.rstrip("…").split()) == 20


def test_sentiment():
    assert sentiment("Revenue growth beats forecasts and shares surge") == "positive"
    assert sentiment("Shares plunge after a profit warning") == "negative"


def test_rss_parsing():
    articles = parse_feed(RSS, "Test Wire")
    assert len(articles) == 1
    assert articles[0]["source"] == "Test Wire"
    assert articles[0]["tickers"] == ["AAPL"]
    assert articles[0]["sentiment"] == "positive"
    assert articles[0]["published_at"] == "2025-08-13T14:00:00+00:00"


def test_feed_rejects_non_web_links():
    unsafe = RSS.replace("https://example.com/apple-results", "javascript:alert(1)")
    assert parse_feed(unsafe, "Test Wire") == []


def test_movers_are_ranked_in_both_directions():
    rows = [
        {"symbol": "A", "change_percent": 2.5},
        {"symbol": "B", "change_percent": -4.0},
        {"symbol": "C", "change_percent": 1.0},
    ]
    result = rank_movers(rows, count=2)
    assert [row["symbol"] for row in result["gainers"]] == ["A", "C"]
    assert [row["symbol"] for row in result["losers"]] == ["B", "C"]


@pytest.mark.asyncio
async def test_news_pagination():
    service = NewsService({}, ttl=600)
    service._cache = [{"id": str(index), "tickers": [], "market": "global"} for index in range(10)]
    service._cached_at = time.monotonic()
    page = await service.get_news(limit=3, offset=3)
    assert [article["id"] for article in page] == ["3", "4", "5"]


def test_watchlist_endpoint_validates_and_returns_stocks(monkeypatch):
    async def fake_watchlist(symbols):
        return [{"symbol": symbol, "history": [100, 101]} for symbol in symbols]

    monkeypatch.setattr("app.main.get_watchlist", fake_watchlist)
    client = TestClient(app)
    response = client.get("/api/watchlist?symbols=AAPL,RELIANCE.NS")
    assert response.status_code == 200
    assert [item["symbol"] for item in response.json()["stocks"]] == ["AAPL", "RELIANCE.NS"]
    assert client.get("/api/watchlist?symbols=").status_code == 400


def test_long_nse_quote_and_candle_routes(monkeypatch):
    async def fake_stock(symbol):
        return {"symbol": symbol, "price": 100}

    async def fake_candles(symbol, period):
        return {"symbol": symbol, "period": period, "candles": [{"open": 99, "high": 102, "low": 98, "close": 100}]}

    monkeypatch.setattr("app.main.get_stock", fake_stock)
    monkeypatch.setattr("app.main.get_candles", fake_candles)
    client = TestClient(app)
    assert client.get("/api/stocks/BHARATFORG.NS").status_code == 200
    response = client.get("/api/stocks/ASIANPAINT.NS/candles?period=6mo")
    assert response.status_code == 200
    assert response.json()["period"] == "6mo"
    assert client.get("/api/stocks/AAPL/candles?period=5y").status_code == 422


def test_english_script_filter_removes_regional_headlines():
    assert is_english_script("Asian Paints shares rise 2%")
    assert not is_english_script("Asian Paints शेयरों में तेजी")
    articles = [
        {"title": "English headline", "summary": "தமிழ் சுருக்கம்"},
        {"title": "हिंदी शीर्षक", "summary": "Hindi article"},
    ]
    result = filter_english_articles(articles)
    assert result == [{"title": "English headline", "summary": ""}]
