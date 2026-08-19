# N-BOT

An Inshorts-style financial news reader: it pulls headlines from multiple publisher feeds, removes duplicates, identifies mentioned stocks, creates short factual summaries, and adds a plain-language “why it matters” note. It also shows delayed stock snapshots for a personal watchlist.

## What is included

- Concurrent RSS ingestion from CNBC, Bloomberg, and Google News, including a Nasdaq-only Google News stream
- Dedicated Indian-market news and US/India market views
- Daily top gainers and losers within tracked liquid large-cap universes
- Personal US/NSE watchlist with 30-day price graphs and daily movement
- Expandable Yahoo Finance candlestick charts with 1M, 3M, 6M, and 1Y ranges
- On-demand Google News searches for every watchlist ticker
- English-only headlines, with optional Google Cloud Translation for regional-language stories
- Short extractive summaries (no API key and no hallucinated facts)
- Stock/company tagging, watchlist filtering, and simple sentiment labels
- Delayed price, daily change, market cap, and company metadata
- Responsive feed UI with publisher links and partial-outage handling
- Ten-minute in-memory caching to avoid hammering publishers

## Run locally

Requires Python 3.11 or newer.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --env-file .env
```

Open <http://127.0.0.1:8000>. API documentation is at <http://127.0.0.1:8000/docs>.

The defaults work without configuration. Use `--env-file .env` when you want to apply changes from the example file.

By default, headlines containing non-Latin scripts are excluded and non-English summaries are hidden. To translate them instead, enable Google Cloud Translation Basic, set `GOOGLE_TRANSLATE_API_KEY` in `.env`, and start Uvicorn with `--env-file .env`. Translated cards are labeled in the UI.

## Verify

```powershell
pip install -r requirements-dev.txt
pytest -q
```

## Deploy to Vercel

The repository includes a root `index.py` Vercel entry point, an explicit FastAPI framework configuration, and pins Python 3.12. Deploy from the project root with Vercel CLI 48.1.8 or newer:

```powershell
npx vercel@latest
npx vercel@latest --prod
```

Alternatively, push the repository to GitHub and import it at <https://vercel.com/new>. Leave Framework Preset, Build Command, Output Directory, and Install Command on their automatically detected defaults.

Optional Vercel environment variables:

- `DEFAULT_WATCHLIST`: comma-separated Yahoo Finance tickers
- `NEWS_CACHE_TTL`: feed-cache duration in seconds
- `NEWS_SOURCES_JSON`: JSON object of additional or replacement RSS feeds
- `GOOGLE_TRANSLATE_API_KEY`: translate regional-language headlines instead of filtering them

## Production roadmap

1. Store normalized articles in PostgreSQL and run ingestion through a background queue.
2. Replace the alias list with a maintained exchange/security master.
3. Use licensed market data and publisher APIs for a commercial deployment.
4. Add an LLM summarizer with strict source grounding, schema validation, and an extractive fallback.
5. Add authentication, saved watchlists, push notifications, publisher rate limits, observability, and moderation.

## Important limitations

This is an information product, not an investment adviser. The summaries are generated from publisher-supplied feed text and can omit context; users should open the original article. `yfinance` is convenient for an MVP but is unofficial and delayed, so use a licensed provider before production or commercial use. Review every publisher’s current terms before redistributing its content.
