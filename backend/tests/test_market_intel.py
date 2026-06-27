from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from django.test import TestCase
from django.core.management import call_command
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from marketdata.exceptions import ProviderQuotaExceededError, ProviderRateLimitError
from marketdata.models import IndexCompositionChange, IndexConstituent, PriceBar, ProviderApiCall, RefreshRun, Stock, StockMetricSnapshot
from marketdata.providers.alphavantage_provider import AlphaVantageProvider
from marketdata.providers.csv_provider import CSVMarketDataProvider
from marketdata.providers.fmp_provider import FMPMarketDataProvider
from marketdata.services import refresh_constituents, refresh_constituents_with_fallback, refresh_prices_for_stock, seed_base_market, upsert_metric_snapshot, upsert_price_bars
from news.classification import classify_information_type
from news.models import NewsArticle, StockNewsLink


class FakeProvider:
    name = "FMP"

    def __init__(self, rows):
        self.rows = rows

    def get_sp500_constituents(self):
        return self.rows

    def get_index_constituents(self, index_symbol):
        return self.rows

    def get_company_profile(self, symbol):
        return {}

    def get_daily_prices(self, symbol, start_date, end_date):
        return []

    def get_latest_quote(self, symbol):
        return None


class ProviderParsingTests(TestCase):
    def test_fmp_constituent_parsing(self):
        parsed = FMPMarketDataProvider.parse_constituent({"symbol": "aapl", "name": "Apple", "sector": "Technology", "subSector": "Hardware"})
        self.assertEqual(parsed["symbol"], "AAPL")
        self.assertEqual(parsed["industry"], "Hardware")
        self.assertEqual(parsed["currency"], "USD")

    def test_fmp_price_parsing(self):
        parsed = FMPMarketDataProvider.parse_price_bar({"date": "2026-01-02", "open": 1, "adjClose": 2, "volume": 3})
        self.assertEqual(parsed["adjusted_close"], 2)

    def test_fmp_provider_uses_mocked_stable_constituent_response(self):
        response = Mock(status_code=200)
        response.ok = True
        response.json.return_value = [{"symbol": "AAPL", "name": "Apple Inc.", "sector": "Technology", "subSector": "Hardware"}]
        with override_settings(FMP_API_KEY="test"), patch("marketdata.providers.fmp_provider.requests.get", return_value=response) as mock_get:
            rows = FMPMarketDataProvider().get_index_constituents("SP500")
        self.assertEqual(rows[0]["symbol"], "AAPL")
        self.assertIn("/sp500-constituent", mock_get.call_args.args[0])

    def test_fmp_metric_parsing(self):
        parsed = FMPMarketDataProvider.parse_metric_snapshot(
            {"symbol": "AAPL", "price": 201.5, "pe": 31.4, "marketCap": 3020000000000, "ytdReturn": 12.45}
        )
        self.assertEqual(parsed["symbol"], "AAPL")
        self.assertEqual(parsed["latest_price"], Decimal("201.5"))
        self.assertEqual(parsed["pe_ratio"], Decimal("31.4"))
        self.assertEqual(parsed["ytd_return"], Decimal("0.1245"))

    def test_alpha_vantage_daily_adjusted_parsing(self):
        payload = {
            "Time Series (Daily)": {
                "2026-01-02": {
                    "1. open": "10.0",
                    "2. high": "12.0",
                    "3. low": "9.5",
                    "4. close": "11.0",
                    "5. adjusted close": "10.5",
                    "6. volume": "12345",
                }
            }
        }
        response = Mock(status_code=200)
        response.ok = True
        response.json.return_value = payload
        with override_settings(ALPHAVANTAGE_API_KEY="test"), patch("marketdata.providers.alphavantage_provider.requests.get", return_value=response):
            rows = AlphaVantageProvider().get_daily_prices("AAPL", date(2026, 1, 1), date(2026, 1, 3))
        self.assertEqual(rows[0]["adjusted_close"], Decimal("10.5"))
        self.assertEqual(rows[0]["volume"], 12345)
        self.assertEqual(ProviderApiCall.objects.filter(provider="alphavantage", success=True).count(), 1)

    def test_alpha_vantage_rate_limit_message(self):
        response = Mock(status_code=200)
        response.ok = True
        response.json.return_value = {"Note": "Thank you for using Alpha Vantage. Our standard API rate limit is 25 requests per day."}
        with override_settings(ALPHAVANTAGE_API_KEY="test"), patch("marketdata.providers.alphavantage_provider.requests.get", return_value=response):
            with self.assertRaises(ProviderRateLimitError):
                AlphaVantageProvider().get_daily_prices("AAPL", date(2026, 1, 1), date(2026, 1, 3))
        self.assertEqual(ProviderApiCall.objects.filter(provider="alphavantage", success=False).count(), 1)

    def test_csv_provider_loads_constituents(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "sp500.csv"
            path.write_text("symbol,name,sector,industry,exchange,currency,country\nAAPL,Apple Inc.,Tech,Hardware,NASDAQ,USD,USA\n")
            rows = CSVMarketDataProvider(path).get_index_constituents("SP500")
        self.assertEqual(rows[0]["symbol"], "AAPL")


class ClassificationTests(TestCase):
    def test_speculation_first(self):
        self.assertEqual(classify_information_type("Company reportedly in talks to acquire rival", ""), "SPECULATION")

    def test_analyst_view(self):
        self.assertEqual(classify_information_type("Analyst raises target after upgrade", ""), "ANALYST_VIEW")

    def test_regulatory(self):
        self.assertEqual(classify_information_type("SEC opens probe into disclosure", ""), "REGULATORY")


class RefreshLogicTests(TestCase):
    def test_constituent_refresh_and_composition_changes(self):
        refresh_constituents(FakeProvider([
            {"symbol": "AAPL", "name": "Apple", "sector": "Technology", "industry": "Hardware", "country": "USA", "currency": "USD"},
            {"symbol": "MSFT", "name": "Microsoft", "sector": "Technology", "industry": "Software", "country": "USA", "currency": "USD"},
        ]))
        self.assertEqual(IndexConstituent.objects.filter(is_active=True).count(), 2)
        self.assertEqual(IndexCompositionChange.objects.filter(change_type="ADDED").count(), 2)

        refresh_constituents(FakeProvider([
            {"symbol": "AAPL", "name": "Apple", "sector": "Technology", "industry": "Hardware", "country": "USA", "currency": "USD"},
            {"symbol": "NVDA", "name": "NVIDIA", "sector": "Technology", "industry": "Semiconductors", "country": "USA", "currency": "USD"},
        ]))
        self.assertFalse(IndexConstituent.objects.get(stock__symbol="MSFT").is_active)
        self.assertEqual(IndexCompositionChange.objects.filter(change_type="REMOVED", stock__symbol="MSFT").count(), 1)
        self.assertEqual(IndexConstituent.objects.filter(is_active=True).count(), 2)

    def test_price_history_upsert(self):
        stock = Stock.objects.create(symbol="AAPL", name="Apple", country="USA", currency="USD")
        upsert_price_bars(stock, [{"date": date(2026, 1, 2), "close": Decimal("10.00"), "adjusted_close": Decimal("10.00")}])
        upsert_price_bars(stock, [{"date": date(2026, 1, 2), "close": Decimal("11.00"), "adjusted_close": Decimal("11.00")}])
        self.assertEqual(PriceBar.objects.count(), 1)
        self.assertEqual(PriceBar.objects.get().close, Decimal("11.0000"))

    def test_stock_metric_snapshot_model_and_missing_values(self):
        stock = Stock.objects.create(symbol="AAPL", name="Apple", country="USA", currency="USD")
        snapshot = upsert_metric_snapshot(
            stock,
            {
                "as_of_date": date(2026, 6, 26),
                "latest_price": Decimal("201.50"),
                "ytd_return": None,
                "pe_ratio": None,
                "market_cap": Decimal("3020000000000"),
                "source": "fmp",
                "raw": {"symbol": "AAPL"},
            },
        )
        self.assertEqual(snapshot.latest_price, Decimal("201.50"))
        self.assertIsNone(snapshot.ytd_return)
        self.assertIsNone(snapshot.pe_ratio)
        self.assertEqual(StockMetricSnapshot.objects.count(), 1)

    def test_refresh_sp500_metrics_symbol(self):
        stock = Stock.objects.create(symbol="AAPL", name="Apple", country="USA", currency="USD")
        with patch(
            "marketdata.management.commands.refresh_sp500_metrics.refresh_metric_for_stock",
            return_value=("fmp", StockMetricSnapshot(stock=stock, as_of_date=date(2026, 6, 26))),
        ) as refresh_mock:
            call_command("refresh_sp500_metrics", "--symbol", "AAPL", "--provider", "fmp")
        self.assertEqual(refresh_mock.call_count, 1)

    def test_refresh_sp500_metrics_limit(self):
        _, index = seed_base_market()
        now = timezone.now()
        for symbol in ["AAPL", "MSFT"]:
            stock = Stock.objects.create(symbol=symbol, name=symbol, country="USA", currency="USD")
            IndexConstituent.objects.create(market_index=index, stock=stock, first_seen_at=now, last_seen_at=now)
        with patch(
            "marketdata.management.commands.refresh_sp500_metrics.refresh_metric_for_stock",
            return_value=("fmp", StockMetricSnapshot(as_of_date=date(2026, 6, 26))),
        ) as refresh_mock:
            call_command("refresh_sp500_metrics", "--provider", "fmp", "--limit", "1")
        self.assertEqual(refresh_mock.call_count, 1)

    def test_auto_falls_back_from_fmp_to_alpha_for_prices(self):
        stock = Stock.objects.create(symbol="AAPL", name="Apple", country="USA", currency="USD")
        fmp = Mock(name="fmp")
        fmp.get_daily_prices.side_effect = ProviderRateLimitError("rate limited")
        alpha = Mock(name="alphavantage")
        alpha.name = "alphavantage"
        alpha.get_daily_prices.return_value = [{"date": date(2026, 1, 2), "close": Decimal("11.00"), "adjusted_close": Decimal("11.00")}]

        with override_settings(MARKETDATA_PRIMARY_PROVIDER="fmp", MARKETDATA_FALLBACK_PROVIDERS=["alphavantage"], ENABLE_PROVIDER_FALLBACK=True):
            with patch("marketdata.services.get_provider", side_effect=lambda name, **kwargs: fmp if name == "fmp" else alpha):
                provider_used, count = refresh_prices_for_stock(stock, date(2026, 1, 1), date(2026, 1, 3), "auto")

        self.assertEqual(provider_used, "alphavantage")
        self.assertEqual(count, 1)

    def test_auto_falls_back_from_fmp_to_csv_for_constituents(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "sp500.csv"
            path.write_text("symbol,name,sector,industry,exchange,currency,country\nAAPL,Apple Inc.,Tech,Hardware,NASDAQ,USD,USA\n")
            fmp = Mock()
            fmp.get_index_constituents.side_effect = ProviderRateLimitError("rate limited")
            csv_provider = CSVMarketDataProvider(path)
            with override_settings(MARKETDATA_PRIMARY_PROVIDER="fmp", MARKETDATA_FALLBACK_PROVIDERS=["csv"], ENABLE_PROVIDER_FALLBACK=True):
                with patch("marketdata.services.get_provider", side_effect=lambda name, **kwargs: fmp if name == "fmp" else csv_provider):
                    summary = refresh_constituents_with_fallback("auto", str(path))
        self.assertEqual(summary["active_constituents"], 1)

    def test_refresh_price_command_continues_after_symbol_failure_and_honors_limit(self):
        seed_base_market()
        now = timezone.now()
        stock_a = Stock.objects.create(symbol="AAPL", name="Apple", country="USA", currency="USD")
        stock_b = Stock.objects.create(symbol="MSFT", name="Microsoft", country="USA", currency="USD")
        index = seed_base_market()[1]
        IndexConstituent.objects.create(market_index=index, stock=stock_a, first_seen_at=now, last_seen_at=now)
        IndexConstituent.objects.create(market_index=index, stock=stock_b, first_seen_at=now, last_seen_at=now)

        def fake_refresh(stock, *args, **kwargs):
            if stock.symbol == "AAPL":
                raise ProviderQuotaExceededError("quota")
            return "alphavantage", 1

        with patch("marketdata.management.commands.refresh_price_history.refresh_prices_for_stock", side_effect=fake_refresh):
            call_command("refresh_price_history", "--index", "SP500", "--limit", "2")

        run = RefreshRun.objects.filter(job_name="refresh_price_history").first()
        self.assertEqual(run.failed_items, 1)
        self.assertEqual(run.successful_items, 1)

    def test_refresh_price_command_limit_processes_only_requested_count(self):
        _, index = seed_base_market()
        now = timezone.now()
        for symbol in ["AAPL", "MSFT"]:
            stock = Stock.objects.create(symbol=symbol, name=symbol, country="USA", currency="USD")
            IndexConstituent.objects.create(market_index=index, stock=stock, first_seen_at=now, last_seen_at=now)

        with patch("marketdata.management.commands.refresh_price_history.refresh_prices_for_stock", return_value=("alphavantage", 1)) as fake_refresh:
            call_command("refresh_price_history", "--index", "SP500", "--limit", "1")

        self.assertEqual(fake_refresh.call_count, 1)

    def test_missing_only_skips_complete_symbol(self):
        market, index = seed_base_market()
        now = timezone.now()
        stock = Stock.objects.create(symbol="AAPL", name="Apple", country="USA", currency="USD")
        IndexConstituent.objects.create(market_index=index, stock=stock, first_seen_at=now, last_seen_at=now)
        PriceBar.objects.create(stock=stock, date=timezone.localdate() - timedelta(days=365 * 3), close=1, adjusted_close=1)
        PriceBar.objects.create(stock=stock, date=timezone.localdate(), close=2, adjusted_close=2)

        with patch("marketdata.management.commands.refresh_price_history.refresh_prices_for_stock") as fake_refresh:
            call_command("refresh_price_history", "--index", "SP500", "--missing-only")

        fake_refresh.assert_not_called()


class ApiTests(TestCase):
    def setUp(self):
        self.market, self.index = seed_base_market()
        now = timezone.now()
        self.stock = Stock.objects.create(symbol="AAPL", name="Apple", country="USA", currency="USD", sector="Technology", industry="Hardware")
        IndexConstituent.objects.create(market_index=self.index, stock=self.stock, sector="Technology", industry="Hardware", first_seen_at=now, last_seen_at=now)
        PriceBar.objects.create(stock=self.stock, date=date(2026, 1, 1), close=Decimal("100.00"), adjusted_close=Decimal("100.00"))
        PriceBar.objects.create(stock=self.stock, date=date(2026, 1, 2), close=Decimal("110.00"), adjusted_close=Decimal("110.00"))
        self.article = NewsArticle.objects.create(
            title="Apple earnings beat estimates",
            url="https://example.com/aapl",
            source_name="Example",
            published_at=now,
            summary="Revenue rose.",
            information_type="EARNINGS",
            sentiment_label="POSITIVE",
        )
        StockNewsLink.objects.create(stock=self.stock, article=self.article)
        StockMetricSnapshot.objects.create(
            stock=self.stock,
            as_of_date=date(2026, 6, 26),
            latest_price=Decimal("201.50"),
            ytd_return=Decimal("0.1245"),
            pe_ratio=Decimal("31.40"),
            market_cap=Decimal("3020000000000"),
            source="fmp",
        )

    def test_dashboard_api(self):
        ProviderApiCall.objects.create(provider="fmp", endpoint_name="daily_prices", success=False, error_type="ProviderRateLimitError", error_message="rate limit")
        response = self.client.get("/api/dashboard/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["active_constituents"], 1)
        self.assertEqual(response.json()["sector_distribution"][0]["sector"], "Technology")
        self.assertIn("provider_status", response.json())
        self.assertEqual(response.json()["provider_status"]["recent_provider_errors"][0]["provider"], "fmp")
        self.assertIn("metrics_coverage", response.json())
        self.assertEqual(response.json()["metrics_coverage"]["stocks_with_ytd_return"], 1)

    def test_stock_detail_api(self):
        response = self.client.get("/api/stocks/AAPL/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["symbol"], "AAPL")
        self.assertIn("returns", response.json())

    def test_news_filter_api(self):
        response = self.client.get("/api/news/top/?information_type=EARNINGS&symbol=AAPL")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 1)

    def test_metrics_api_sorting_by_ytd_and_filtering(self):
        response = self.client.get("/api/indexes/SP500/metrics/?sort=ytd_return&order=desc&sector=Technology")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["results"][0]["symbol"], "AAPL")
        self.assertEqual(response.json()["results"][0]["ytd_return"], 0.1245)

    def test_metrics_api_sorting_by_pe_ratio(self):
        response = self.client.get("/api/indexes/SP500/metrics/?sort=pe_ratio&order=asc")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["results"][0]["pe_ratio"], 31.4)
