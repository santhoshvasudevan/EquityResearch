# Data Sources

## Primary Source

Financial Modeling Prep (FMP) is the active MVP data provider.
FMP is primary for S&P 500 constituents and metric snapshots. Alpha Vantage remains available for explicit single-symbol price debugging, but it is not used by default for bulk S&P 500 refresh. A local CSV provider is available for S&P 500 constituent bootstrap without consuming API quota.

## Endpoints Used

- S&P 500 constituents: `/stable/sp500-constituent`
- Company profile: `/stable/profile?symbol={symbol}`
- Quote / metric snapshot: `/stable/quote?symbol={symbol}`
- Historical prices: `/stable/historical-price-eod/full?symbol={symbol}`
- Market news: `/stable/news/stock-latest`
- Stock news: `/stable/news/stock?symbols={symbol}`

## API Key

Set `FMP_API_KEY` in `.env`. Live refresh commands fail fast if the key is missing or still set to the placeholder value.

## Caching Strategy

All external data is written to PostgreSQL:

- Constituents are stored in `IndexConstituent`.
- Composition additions/removals are stored in `IndexCompositionChange`.
- Price bars are upserted by `stock + date + source`.
- Metric snapshots are upserted by `stock + as_of_date + source`.
- News articles are upserted by URL and linked to stocks through `StockNewsLink`.
- Provider usage is tracked in `ProviderApiCall`.
- Refresh progress is tracked in `RefreshRun` and `RefreshItemStatus`.

The frontend never calls FMP directly.

## Limitations

This MVP tracks index changes from the first time the local cache is populated. It does not reconstruct historical S&P 500 membership before that date. Three-year history, charts, and news are deferred from default refreshes to protect API quota.
