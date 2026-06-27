# fintrack-market-intel

Local market intelligence dashboard for tracking the S&P 500.

Current MVP: S&P 500 YTD returns and P/E ratio dashboard. The app stores provider data in PostgreSQL first, keeps external API access inside backend provider adapters, and lets the React frontend call only the local backend.

## Setup

1. Install Python 3.12+, Node.js, npm, and Docker.
2. Copy `.env.example` to `.env` if needed and set `FMP_API_KEY`.
3. Start the local stack:

```bash
make dev
```

`make dev` starts PostgreSQL, installs dependencies, runs migrations, starts Django, and starts Vite.
Python dependencies are installed into a project-local `.venv`.

## Refresh Data

```bash
make refresh
```

This uses conservative defaults: start the database, run migrations, seed the base market, refresh S&P 500 constituents, and refresh at most 50 missing/stale metric snapshots. It does not fetch 3 years of prices or news by default.

Useful metric refresh commands:

```bash
make refresh-metrics
make refresh-metrics-small
make refresh-metric-symbol
```

## Tests

```bash
make test
```

Backend tests use mocked provider data and do not call FMP.

## Local Ports

- Backend: `http://marketintel.localhost:8171`
- Frontend: `http://marketintel-ui.localhost:5179`
- PostgreSQL: `localhost:5547`
- Database: `fintrack_market_intel`
- Container: `fintrack_market_intel_postgres`

## Environment

Required values are documented in `.env.example`. `FMP_API_KEY` must be set before live refresh commands will call FMP.
