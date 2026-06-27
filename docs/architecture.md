# Architecture

## Backend

The Django backend lives in `backend/` and exposes DRF endpoints under `/api/`.

- `marketdata`: markets, indexes, stocks, constituents, composition changes, and prices.
- `news`: articles, stock-news links, watchlists, and rule-based classification.
- `api`: serializers and read/write API views used by the frontend.

## Current MVP

The active MVP path is S&P 500 metric snapshots: latest price, YTD return, P/E ratio, market cap, source, and last refreshed timestamp. Price history, news, speculation classification, and alerts remain in the architecture but are deferred from the default refresh flow.

## Frontend

The React + Vite frontend lives in `frontend/`.

Pages:

- `/`: dashboard focused on YTD winners/losers, P/E rankings, coverage, sector distribution, and data status.
- `/indexes/SP500`: sortable S&P 500 metrics table with sector/search filters.
- `/stocks/:symbol`: company detail with latest price, YTD return, P/E ratio, market cap, source, and last refresh.
- `/news`: filtered news stream.
- `/watchlist`: default watchlist add/remove.

## Provider Abstraction

External calls are isolated behind provider classes:

- `marketdata.providers.base.MarketDataProvider`
- `marketdata.providers.fmp_provider.FMPMarketDataProvider`
- `marketdata.providers.alphavantage_provider.AlphaVantageProvider`
- `marketdata.providers.csv_provider.CSVMarketDataProvider`
- `news.providers.base.NewsProvider`
- `news.providers.fmp_provider.FMPNewsProvider`

Views and management commands use provider interfaces instead of hardcoding FMP endpoints.
Provider capability flags decide which providers can serve each job. `auto` uses FMP first, then configured fallbacks such as Alpha Vantage for prices and CSV for constituents.

## Data Refresh Flow

`refresh_market_intel` runs:

1. `seed_markets`
2. `refresh_sp500_constituents`
3. `refresh_sp500_metrics --provider fmp --missing-only --limit 50`

All provider responses are normalized and cached in PostgreSQL before being served to the frontend. The constituent refresh stores the S&P 500 list directly from FMP's constituent payload and does not make one profile call per constituent.
Refreshes write `RefreshRun` and `RefreshItemStatus` rows so progress can be inspected and resumed. Provider calls write `ProviderApiCall` rows for quota/error visibility.

Historical price and news commands still exist for later phases, but `make refresh` does not call them.

## News Classification

The MVP uses deterministic keyword rules in `news/classification.py`. Speculation is classified before analyst, earnings, regulatory, legal, macro, and M&A rules so unconfirmed language is not presented as fact.
