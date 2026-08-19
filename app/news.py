import asyncio
import hashlib
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import quote_plus, urlsplit

import httpx

from .language import filter_english_articles, is_english_script
from .summarizer import clean_text, concise_summary, sentiment, why_it_matters
from .tickers import extract_tickers


def _child_text(element: ET.Element, names: tuple[str, ...]) -> str:
    for child in element:
        local_name = child.tag.split("}")[-1].lower()
        if local_name in names and child.text:
            return child.text.strip()
    return ""


def _date(value: str) -> datetime:
    if not value:
        return datetime.now(timezone.utc)
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return datetime.now(timezone.utc)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def parse_feed(xml: str, source: str) -> list[dict[str, Any]]:
    root = ET.fromstring(xml)
    entries = [node for node in root.iter() if node.tag.split("}")[-1].lower() in ("item", "entry")]
    articles: list[dict[str, Any]] = []
    for entry in entries:
        title = clean_text(_child_text(entry, ("title",)))
        description = _child_text(entry, ("description", "summary", "content"))
        link = _child_text(entry, ("link",))
        if not link:
            link_node = next((c for c in entry if c.tag.split("}")[-1].lower() == "link"), None)
            link = link_node.attrib.get("href", "") if link_node is not None else ""
        if not title or urlsplit(link).scheme not in ("http", "https"):
            continue
        published = _date(_child_text(entry, ("pubdate", "published", "updated", "date")))
        publisher = clean_text(_child_text(entry, ("source",))) or source
        full_text = f"{title}. {clean_text(description)}"
        tickers = extract_tickers(full_text)
        articles.append({
            "id": hashlib.sha256(link.encode()).hexdigest()[:16],
            "title": title,
            "summary": concise_summary(title, description),
            "why_it_matters": why_it_matters(full_text, tickers),
            "source": publisher,
            "aggregator": source if publisher != source else None,
            "url": link,
            "published_at": published.isoformat(),
            "tickers": tickers,
            "sentiment": sentiment(full_text),
            "market": "india" if "india" in source.lower() else "global",
        })
    return articles


class NewsService:
    def __init__(self, sources: dict[str, str], ttl: int = 600, translation_api_key: str | None = None) -> None:
        self.sources = sources
        self.ttl = ttl
        self.translation_api_key = translation_api_key
        self._cached_at = 0.0
        self._cache: list[dict[str, Any]] = []
        self._symbol_cache: dict[str, tuple[float, list[dict[str, Any]]]] = {}
        self.errors: dict[str, str] = {}

    async def _fetch_source(self, client: httpx.AsyncClient, source: str, url: str) -> list[dict[str, Any]]:
        response = await client.get(url)
        response.raise_for_status()
        return await self._english_articles(client, parse_feed(response.text, source))

    async def _english_articles(
        self,
        client: httpx.AsyncClient,
        articles: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        if not self.translation_api_key:
            return filter_english_articles(articles)

        jobs: list[tuple[dict[str, Any], str]] = []
        for article in articles:
            for field in ("title", "summary"):
                if article.get(field) and not is_english_script(article[field]):
                    jobs.append((article, field))
        try:
            # Google Translation Basic accepts at most 128 strings per request.
            for start in range(0, len(jobs), 100):
                batch = jobs[start:start + 100]
                response = await client.post(
                    "https://translation.googleapis.com/language/translate/v2",
                    params={"key": self.translation_api_key},
                    json={"q": [article[field] for article, field in batch], "target": "en", "format": "text"},
                )
                response.raise_for_status()
                translated = response.json()["data"]["translations"]
                if len(translated) != len(batch):
                    raise ValueError("Translation response length mismatch")
                for (article, field), result in zip(batch, translated):
                    article[field] = clean_text(result["translatedText"])
                    article["translated"] = True
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            self.errors["Translation"] = "Unavailable"
        return filter_english_articles(articles)

    async def refresh(self) -> list[dict[str, Any]]:
        headers = {"User-Agent": "N-BOT/0.1 (+financial-news-reader)"}
        async with httpx.AsyncClient(timeout=12, follow_redirects=True, headers=headers) as client:
            results = await asyncio.gather(
                *(self._fetch_source(client, name, url) for name, url in self.sources.items()),
                return_exceptions=True,
            )
        combined: list[dict[str, Any]] = []
        errors: dict[str, str] = {}
        for source, result in zip(self.sources, results):
            if isinstance(result, Exception):
                errors[source] = type(result).__name__
            else:
                combined.extend(result)
        deduped = {article["url"].split("?")[0]: article for article in combined}
        fresh = sorted(deduped.values(), key=lambda item: item["published_at"], reverse=True)
        # Do not erase usable cached data during a transient total outage.
        if fresh:
            self._cache = fresh
            self._cached_at = time.monotonic()
        self.errors = errors
        return self._cache

    async def get_news(
        self,
        symbols: set[str] | None = None,
        limit: int = 30,
        market: str | None = None,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        if not self._cache or time.monotonic() - self._cached_at >= self.ttl:
            await self.refresh()
        articles = self._cache
        if symbols:
            articles = [article for article in articles if symbols.intersection(article["tickers"])]
        if market:
            articles = [article for article in articles if article["market"] == market]
        return articles[offset:offset + limit]

    async def get_symbol_news(
        self,
        symbols: set[str],
        limit: int = 40,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """Fetch targeted Google News results so any valid watchlist ticker works."""
        now = time.monotonic()
        missing = [
            symbol for symbol in sorted(symbols)[:12]
            if symbol not in self._symbol_cache or now - self._symbol_cache[symbol][0] >= self.ttl
        ]
        if missing:
            headers = {"User-Agent": "N-BOT/0.1 (+financial-news-reader)"}
            async with httpx.AsyncClient(timeout=12, follow_redirects=True, headers=headers) as client:
                async def fetch(symbol: str):
                    is_india = symbol.endswith((".NS", ".BO"))
                    bare = symbol.rsplit(".", 1)[0]
                    query = f'"{bare}" {"NSE OR BSE" if is_india else "stock"} when:3d'
                    locale = "hl=en-IN&gl=IN&ceid=IN%3Aen" if is_india else "hl=en-US&gl=US&ceid=US%3Aen"
                    url = f"https://news.google.com/rss/search?q={quote_plus(query)}&{locale}"
                    articles = await self._fetch_source(
                        client,
                        "Google News · Watchlist India" if is_india else "Google News · Watchlist",
                        url,
                    )
                    for article in articles:
                        article["tickers"] = sorted(set(article["tickers"]) | {symbol})
                    return symbol, articles

                results = await asyncio.gather(*(fetch(symbol) for symbol in missing), return_exceptions=True)
            for symbol, result in zip(missing, results):
                if isinstance(result, Exception):
                    self.errors[f"Watchlist:{symbol}"] = type(result).__name__
                else:
                    cached_symbol, articles = result
                    self._symbol_cache[cached_symbol] = (time.monotonic(), articles)

        combined = [
            article
            for symbol in sorted(symbols)[:12]
            for article in self._symbol_cache.get(symbol, (0, []))[1]
        ]
        deduped = {article["url"].split("?")[0]: article for article in combined}
        ordered = sorted(deduped.values(), key=lambda item: item["published_at"], reverse=True)
        return ordered[offset:offset + limit]
