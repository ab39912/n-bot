import json
import os
from dataclasses import dataclass, field


DEFAULT_SOURCES = {
    "CNBC": "https://www.cnbc.com/id/10000664/device/rss/rss.html",
    "Bloomberg": "https://feeds.bloomberg.com/markets/news.rss",
    "Google News · Nasdaq": "https://news.google.com/rss/search?q=site%3Anasdaq.com%20stocks%20OR%20markets%20when%3A3d&hl=en-US&gl=US&ceid=US%3Aen",
    "Google News · Markets": "https://news.google.com/rss/search?q=stock%20market%20OR%20financial%20markets%20when%3A1d&hl=en-US&gl=US&ceid=US%3Aen",
    "Google News · India": "https://news.google.com/rss/search?q=Indian%20stock%20market%20OR%20Nifty%20OR%20Sensex%20when%3A1d&hl=en-IN&gl=IN&ceid=IN%3Aen",
}


@dataclass(frozen=True)
class Settings:
    news_sources: dict[str, str] = field(default_factory=lambda: DEFAULT_SOURCES.copy())
    cache_ttl: int = 600
    default_watchlist: tuple[str, ...] = ("AAPL", "MSFT", "NVDA", "AMZN", "TSLA")
    google_translate_api_key: str | None = None

    @classmethod
    def from_env(cls) -> "Settings":
        sources = DEFAULT_SOURCES.copy()
        raw_sources = os.getenv("NEWS_SOURCES_JSON")
        if raw_sources:
            sources.update(json.loads(raw_sources))
        watchlist = tuple(
            symbol.strip().upper()
            for symbol in os.getenv("DEFAULT_WATCHLIST", "AAPL,MSFT,NVDA,AMZN,TSLA").split(",")
            if symbol.strip()
        )
        return cls(
            news_sources=sources,
            cache_ttl=int(os.getenv("NEWS_CACHE_TTL", "600")),
            default_watchlist=watchlist,
            google_translate_api_key=os.getenv("GOOGLE_TRANSLATE_API_KEY") or None,
        )
