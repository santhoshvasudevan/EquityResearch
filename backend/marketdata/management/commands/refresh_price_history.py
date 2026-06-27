from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from marketdata.models import IndexConstituent, MarketIndex, RefreshRun, Stock
from marketdata.services import (
    finish_refresh_run,
    has_price_history,
    mark_refresh_item,
    refresh_prices_for_stock,
    start_refresh_run,
)


class Command(BaseCommand):
    help = "Refresh historical daily price bars for an index or symbol."

    def add_arguments(self, parser):
        parser.add_argument("--index", default=None)
        parser.add_argument("--symbol", default=None)
        parser.add_argument("--years", type=int, default=3)
        parser.add_argument("--provider", default="auto")
        parser.add_argument("--limit", type=int, default=None)
        parser.add_argument("--resume", action="store_true")
        parser.add_argument("--missing-only", action="store_true")
        parser.add_argument("--fail-fast", action="store_true")

    def handle(self, *args, **options):
        if not options["index"] and not options["symbol"]:
            raise CommandError("Provide --index SP500 or --symbol AAPL")
        to_date = timezone.localdate()
        from_date = to_date - timedelta(days=365 * options["years"])
        if options["symbol"]:
            stocks = list(Stock.objects.filter(symbol=options["symbol"].upper()))
        else:
            market_index = MarketIndex.objects.get(symbol=options["index"].upper())
            stocks = [c.stock for c in IndexConstituent.objects.filter(market_index=market_index, is_active=True).select_related("stock")]
        if options["missing_only"]:
            stocks = [stock for stock in stocks if not has_price_history(stock, from_date, to_date)]
        if options["resume"]:
            previous = RefreshRun.objects.filter(job_name="refresh_price_history", status__in=["RUNNING", "PARTIAL"]).order_by("-started_at").first()
            if previous:
                completed = set(previous.items.filter(status="SUCCESS").values_list("item_key", flat=True))
                stocks = [stock for stock in stocks if stock.symbol not in completed]
        limit = options["limit"] if options["limit"] is not None else settings.MAX_PRICE_REFRESH_SYMBOLS_PER_RUN
        stocks = stocks[:limit] if limit else stocks
        run = start_refresh_run(
            "refresh_price_history",
            provider_primary=settings.MARKETDATA_PRIMARY_PROVIDER,
            provider_fallbacks=",".join(settings.MARKETDATA_FALLBACK_PROVIDERS),
            total_items=len(stocks),
        )
        total = 0
        for stock in stocks:
            try:
                provider_used, count = refresh_prices_for_stock(stock, from_date, to_date, options["provider"], options["fail_fast"])
                total += count
                mark_refresh_item(run, "stock_price", stock.symbol, "SUCCESS", provider_used=provider_used)
                self.stdout.write(f"{stock.symbol}: upserted {count} bars from {provider_used}")
            except Exception as exc:
                mark_refresh_item(run, "stock_price", stock.symbol, "FAILED", error=exc)
                self.stdout.write(self.style.WARNING(f"{stock.symbol}: skipped after provider failures: {exc}"))
                if options["fail_fast"]:
                    raise
        finish_refresh_run(run)
        self.stdout.write(self.style.SUCCESS(f"Price history refresh complete. Stocks: {len(stocks)} Bars: {total}"))
