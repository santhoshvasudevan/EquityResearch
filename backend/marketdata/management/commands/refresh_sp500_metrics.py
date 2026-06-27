from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from marketdata.models import IndexConstituent, MarketIndex, Stock
from marketdata.services import (
    finish_refresh_run,
    mark_refresh_item,
    metric_snapshot_is_stale,
    refresh_metric_for_stock,
    seed_base_market,
    start_refresh_run,
)


class Command(BaseCommand):
    help = "Refresh lightweight S&P 500 metric snapshots: latest price, YTD return, P/E, and market cap."

    def add_arguments(self, parser):
        parser.add_argument("--provider", default="fmp")
        parser.add_argument("--limit", type=int, default=50)
        parser.add_argument("--missing-only", action="store_true")
        parser.add_argument("--stale-hours", type=int, default=24)
        parser.add_argument("--symbol", default=None)
        parser.add_argument("--fail-fast", action="store_true")

    def handle(self, *args, **options):
        if options["provider"] not in {"fmp", "auto"}:
            raise CommandError("MVP metric refresh supports --provider fmp or auto. Alpha Vantage is not used for bulk metrics.")

        seed_base_market()
        provider_name = settings.MARKETDATA_PRIMARY_PROVIDER if options["provider"] == "auto" else options["provider"]
        if provider_name != "fmp":
            raise CommandError("MVP metric refresh defaults to FMP only to avoid bulk fallback quota usage.")

        if options["symbol"]:
            stocks = list(Stock.objects.filter(symbol=options["symbol"].upper()))
        else:
            market_index = MarketIndex.objects.get(symbol="SP500")
            stocks = [
                item.stock
                for item in IndexConstituent.objects.filter(market_index=market_index, is_active=True)
                .select_related("stock")
                .order_by("stock__symbol")
            ]

        if options["missing_only"]:
            stocks = [stock for stock in stocks if metric_snapshot_is_stale(stock, options["stale_hours"])]
        if options["limit"] and not options["symbol"]:
            stocks = stocks[: options["limit"]]

        run = start_refresh_run(
            "refresh_sp500_metrics",
            provider_primary=provider_name,
            provider_fallbacks="",
            total_items=len(stocks),
        )
        refreshed = 0
        failed = 0
        for stock in stocks:
            try:
                provider_used, snapshot = refresh_metric_for_stock(stock, provider_name, options["fail_fast"])
                mark_refresh_item(run, "stock_metric", stock.symbol, "SUCCESS", provider_used=provider_used)
                refreshed += 1
                self.stdout.write(f"{stock.symbol}: metrics refreshed from {provider_used} as of {snapshot.as_of_date}")
            except Exception as exc:
                failed += 1
                mark_refresh_item(run, "stock_metric", stock.symbol, "FAILED", error=exc)
                self.stdout.write(self.style.WARNING(f"{stock.symbol}: metrics skipped: {exc}"))
                if options["fail_fast"]:
                    raise
        finish_refresh_run(run)
        self.stdout.write(self.style.SUCCESS(f"S&P 500 metrics refresh complete. Refreshed: {refreshed} Failed: {failed}"))
