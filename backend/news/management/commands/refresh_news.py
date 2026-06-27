from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from marketdata.models import IndexConstituent, MarketIndex
from marketdata.services import finish_refresh_run, mark_refresh_item, start_refresh_run, stock_returns
from news.models import WatchlistItem
from news.providers.registry import get_news_provider, news_provider_names_for
from news.services import refresh_news


class Command(BaseCommand):
    help = "Refresh broad and stock-specific news."

    def add_arguments(self, parser):
        parser.add_argument("--index", default=None)
        parser.add_argument("--symbol", default=None)
        parser.add_argument("--provider", default="auto")
        parser.add_argument("--limit", type=int, default=None)
        parser.add_argument("--fail-fast", action="store_true")

    def handle(self, *args, **options):
        if not options["index"] and not options["symbol"]:
            raise CommandError("Provide --index SP500 or --symbol AAPL")
        if options["symbol"]:
            symbols = [options["symbol"].upper()]
        else:
            market_index = MarketIndex.objects.get(symbol=options["index"].upper())
            watchlist_symbols = list(WatchlistItem.objects.select_related("stock").values_list("stock__symbol", flat=True))
            constituents = IndexConstituent.objects.filter(market_index=market_index, is_active=True).select_related("stock")
            mover_rows = []
            for constituent in constituents:
                one_day = stock_returns(constituent.stock).get("1D")
                if one_day is not None:
                    mover_rows.append((abs(one_day), constituent.stock.symbol))
            mover_symbols = [symbol for _, symbol in sorted(mover_rows, reverse=True)[:25]]
            fallback_symbols = list(constituents.values_list("stock__symbol", flat=True)[:25])
            symbols = sorted(set(watchlist_symbols + mover_symbols + fallback_symbols))
        limit = options["limit"] if options["limit"] is not None else settings.MAX_NEWS_REFRESH_SYMBOLS_PER_RUN
        symbols = symbols[:limit] if limit else symbols
        run = start_refresh_run(
            "refresh_news",
            provider_primary=settings.NEWS_PRIMARY_PROVIDER,
            provider_fallbacks=",".join(settings.NEWS_FALLBACK_PROVIDERS),
            total_items=max(len(symbols), 1),
        )
        saved = 0
        provider_errors = []
        for provider_name in news_provider_names_for("market_news", options["provider"]):
            try:
                saved += refresh_news(get_news_provider(provider_name), symbols=symbols, market_limit=limit or 50)
                mark_refresh_item(run, "news", provider_name, "SUCCESS", provider_used=provider_name)
                break
            except Exception as exc:
                provider_errors.append(f"{provider_name}: {exc}")
                mark_refresh_item(run, "news", provider_name, "FAILED", error=exc)
                self.stdout.write(self.style.WARNING(f"{provider_name}: news refresh failed: {exc}"))
                if options["fail_fast"]:
                    raise
        finish_refresh_run(run)
        for error in provider_errors:
            self.stdout.write(self.style.WARNING(error))
        self.stdout.write(self.style.SUCCESS(f"News refresh complete. Articles saved/updated: {saved}"))
