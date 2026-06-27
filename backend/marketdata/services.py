from datetime import timedelta
from decimal import Decimal

from django.db.models import Count
from django.utils import timezone

from .exceptions import ProviderError
from .models import IndexCompositionChange, IndexConstituent, Market, MarketIndex, PriceBar, ProviderApiCall, RefreshItemStatus, RefreshRun, Stock, StockMetricSnapshot
from .providers.registry import get_provider, provider_names_for


def seed_base_market():
    market, _ = Market.objects.update_or_create(
        name="United States",
        defaults={"country": "USA", "currency": "USD", "timezone": "America/New_York", "is_active": True},
    )
    index, _ = MarketIndex.objects.update_or_create(
        symbol="SP500",
        defaults={
            "market": market,
            "name": "S&P 500",
            "provider_symbol": "sp500",
            "description": "United States large-cap equity index.",
            "is_active": True,
        },
    )
    return market, index


def refresh_constituents(provider, index_symbol="SP500"):
    _, market_index = seed_base_market()
    now = timezone.now()
    incoming = provider.get_index_constituents(index_symbol)
    incoming_symbols = {row["symbol"] for row in incoming if row.get("symbol")}
    active_symbols = set(IndexConstituent.objects.filter(market_index=market_index, is_active=True).values_list("stock__symbol", flat=True))
    added = incoming_symbols - active_symbols
    removed = active_symbols - incoming_symbols
    updated = 0

    for row in incoming:
        symbol = row.get("symbol")
        if not symbol:
            continue
        data = row
        stock, _ = Stock.objects.update_or_create(
            symbol=symbol,
            defaults={
                "name": data.get("name") or symbol,
                "exchange": data.get("exchange") or "",
                "country": data.get("country") or "USA",
                "currency": data.get("currency") or "USD",
                "sector": data.get("sector") or "",
                "industry": data.get("industry") or "",
                "market_cap": data.get("market_cap"),
                "isin": data.get("isin") or "",
                "provider": provider.name,
                "provider_id": data.get("provider_id") or "",
                "is_active": True,
            },
        )
        constituent, created = IndexConstituent.objects.update_or_create(
            market_index=market_index,
            stock=stock,
            defaults={
                "sector": stock.sector,
                "industry": stock.industry,
                "is_active": True,
                "first_seen_at": now,
                "last_seen_at": now,
            },
        )
        updated += 1

    for symbol in added:
        stock = Stock.objects.get(symbol=symbol)
        IndexCompositionChange.objects.get_or_create(
            market_index=market_index,
            stock=stock,
            change_type=IndexCompositionChange.ADDED,
            detected_at=now,
            defaults={"source": provider.name, "notes": "Detected during S&P 500 constituent refresh."},
        )

    for symbol in removed:
        stock = Stock.objects.get(symbol=symbol)
        IndexConstituent.objects.filter(market_index=market_index, stock=stock).update(is_active=False, last_seen_at=now)
        IndexCompositionChange.objects.get_or_create(
            market_index=market_index,
            stock=stock,
            change_type=IndexCompositionChange.REMOVED,
            detected_at=now,
            defaults={"source": provider.name, "notes": "No longer present in provider constituent list."},
        )

    return {
        "active_constituents": IndexConstituent.objects.filter(market_index=market_index, is_active=True).count(),
        "added": len(added),
        "removed": len(removed),
        "updated": updated,
    }


def refresh_constituents_with_fallback(provider="auto", csv_path=None, fail_fast=False):
    errors = []
    for provider_name in provider_names_for("index_constituents", provider):
        try:
            return refresh_constituents(get_provider(provider_name, csv_path=csv_path), "SP500")
        except ProviderError as exc:
            errors.append(f"{provider_name}: {type(exc).__name__}: {exc}")
            if fail_fast:
                raise
    return {"active_constituents": IndexConstituent.objects.filter(is_active=True).count(), "added": 0, "removed": 0, "updated": 0, "errors": errors}


def upsert_price_bars(stock, bars, source="FMP"):
    count = 0
    for bar in bars:
        if not bar.get("date"):
            continue
        PriceBar.objects.update_or_create(
            stock=stock,
            date=bar["date"],
            source=source,
            defaults={
                "open": bar.get("open"),
                "high": bar.get("high"),
                "low": bar.get("low"),
                "close": bar.get("close"),
                "adjusted_close": bar.get("adjusted_close"),
                "volume": bar.get("volume"),
            },
        )
        count += 1
    return count


def calculate_ytd_return_from_cached_prices(stock, as_of_date=None):
    as_of_date = as_of_date or timezone.localdate()
    first_day = as_of_date.replace(month=1, day=1)
    first_bar = PriceBar.objects.filter(stock=stock, date__gte=first_day, date__lte=as_of_date).order_by("date").first()
    latest_bar = PriceBar.objects.filter(stock=stock, date__lte=as_of_date).order_by("-date").first()
    if not first_bar or not latest_bar or not price_value(first_bar) or not price_value(latest_bar):
        return None
    return (price_value(latest_bar) / price_value(first_bar)) - Decimal("1")


def upsert_metric_snapshot(stock, snapshot, source=None):
    as_of_date = snapshot.get("as_of_date") or timezone.localdate()
    ytd_return = snapshot.get("ytd_return")
    if ytd_return is None:
        ytd_return = calculate_ytd_return_from_cached_prices(stock, as_of_date)
    saved, _ = StockMetricSnapshot.objects.update_or_create(
        stock=stock,
        as_of_date=as_of_date,
        source=source or snapshot.get("source") or "fmp",
        defaults={
            "latest_price": snapshot.get("latest_price"),
            "ytd_return": ytd_return,
            "pe_ratio": snapshot.get("pe_ratio"),
            "market_cap": snapshot.get("market_cap"),
            "provider_payload": snapshot.get("raw") or snapshot.get("provider_payload") or {},
        },
    )
    if saved.market_cap is not None:
        Stock.objects.filter(pk=stock.pk).update(market_cap=int(saved.market_cap))
    return saved


def latest_metric_snapshot(stock):
    return stock.metric_snapshots.order_by("-as_of_date", "-updated_at").first()


def metric_snapshot_is_stale(stock, stale_hours):
    snapshot = latest_metric_snapshot(stock)
    if not snapshot:
        return True
    if stale_hours is None:
        return False
    return snapshot.updated_at < timezone.now() - timedelta(hours=stale_hours)


def refresh_metric_for_stock(stock, provider_name="fmp", fail_fast=False):
    provider_obj = get_provider(provider_name)
    try:
        snapshot = provider_obj.get_stock_metric_snapshot(stock.symbol)
        saved = upsert_metric_snapshot(stock, snapshot, source=provider_obj.name)
        return provider_obj.name, saved
    except ProviderError:
        if fail_fast:
            raise
        raise


def metrics_coverage(market_index):
    active = IndexConstituent.objects.filter(market_index=market_index, is_active=True).select_related("stock")
    stock_ids = [row.stock_id for row in active]
    latest = latest_metric_snapshots_for_stock_ids(stock_ids)
    snapshots = list(latest.values())
    last_refreshed = max((snapshot.updated_at for snapshot in snapshots), default=None)
    return {
        "stocks_with_ytd_return": sum(1 for snapshot in snapshots if snapshot.ytd_return is not None),
        "stocks_with_pe_ratio": sum(1 for snapshot in snapshots if snapshot.pe_ratio is not None),
        "last_refreshed_at": last_refreshed,
    }


def latest_metric_snapshots_for_stock_ids(stock_ids):
    snapshots = {}
    for snapshot in StockMetricSnapshot.objects.filter(stock_id__in=stock_ids).order_by("stock_id", "-as_of_date", "-updated_at"):
        snapshots.setdefault(snapshot.stock_id, snapshot)
    return snapshots


def ranked_metric_rows(market_index, field, descending=True, limit=10, positive_only=False):
    constituents = IndexConstituent.objects.filter(market_index=market_index, is_active=True).select_related("stock")
    latest = latest_metric_snapshots_for_stock_ids([row.stock_id for row in constituents])
    rows = []
    for constituent in constituents:
        snapshot = latest.get(constituent.stock_id)
        value = getattr(snapshot, field) if snapshot else None
        if value is None:
            continue
        if positive_only and value <= 0:
            continue
        rows.append(metric_row(constituent, snapshot))
    rows.sort(key=lambda row: row[field] if row[field] is not None else Decimal("-999999"), reverse=descending)
    return rows[:limit]


def metric_row(constituent, snapshot=None):
    stock = constituent.stock
    snapshot = snapshot or latest_metric_snapshot(stock)
    return {
        "symbol": stock.symbol,
        "name": stock.name,
        "sector": stock.sector or constituent.sector,
        "industry": stock.industry or constituent.industry,
        "latest_price": snapshot.latest_price if snapshot else None,
        "ytd_return": snapshot.ytd_return if snapshot else None,
        "pe_ratio": snapshot.pe_ratio if snapshot else None,
        "market_cap": snapshot.market_cap if snapshot else stock.market_cap,
        "source": snapshot.source if snapshot else "",
        "last_refreshed_at": snapshot.updated_at if snapshot else None,
    }


def has_price_history(stock, start_date, end_date):
    return PriceBar.objects.filter(stock=stock, date__lte=start_date).exists() and PriceBar.objects.filter(stock=stock, date__gte=end_date).exists()


def start_refresh_run(job_name, provider_primary="", provider_fallbacks="", total_items=0):
    return RefreshRun.objects.create(
        job_name=job_name,
        provider_primary=provider_primary or "",
        provider_fallbacks=provider_fallbacks or "",
        total_items=total_items,
    )


def finish_refresh_run(run):
    run.status = "COMPLETED" if run.failed_items == 0 else "PARTIAL"
    run.finished_at = timezone.now()
    run.save(update_fields=["status", "finished_at"])


def mark_refresh_item(run, item_type, item_key, status, provider_used="", error=None):
    now = timezone.now()
    item, _ = RefreshItemStatus.objects.get_or_create(
        refresh_run=run,
        item_type=item_type,
        item_key=item_key,
        defaults={"started_at": now},
    )
    item.status = status
    item.provider_used = provider_used or item.provider_used
    item.error_type = type(error).__name__ if error else ""
    item.error_message = str(error)[:1000] if error else ""
    item.finished_at = now
    item.save()
    run.processed_items = run.items.exclude(status="PENDING").count()
    run.successful_items = run.items.filter(status="SUCCESS").count()
    run.failed_items = run.items.filter(status="FAILED").count()
    run.skipped_items = run.items.filter(status="SKIPPED").count()
    run.save(update_fields=["processed_items", "successful_items", "failed_items", "skipped_items"])


def refresh_prices_for_stock(stock, start_date, end_date, provider="auto", fail_fast=False):
    errors = []
    for provider_name in provider_names_for("daily_prices", provider):
        provider_obj = get_provider(provider_name)
        try:
            bars = provider_obj.get_daily_prices(stock.symbol, start_date, end_date)
            if not bars:
                raise ProviderError(f"{provider_name} returned no price bars for {stock.symbol}.")
            count = upsert_price_bars(stock, bars, source=provider_obj.name)
            return provider_obj.name, count
        except ProviderError as exc:
            errors.append(exc)
            if fail_fast:
                raise
    if errors:
        raise errors[-1]
    raise ProviderError(f"No provider supports daily_prices for {stock.symbol}.")


def provider_status():
    last_price = RefreshRun.objects.filter(job_name="refresh_price_history", successful_items__gt=0).order_by("-finished_at", "-started_at").first()
    last_metrics = RefreshRun.objects.filter(job_name="refresh_sp500_metrics", successful_items__gt=0).order_by("-finished_at", "-started_at").first()
    last_constituent = RefreshRun.objects.filter(job_name="refresh_sp500_constituents", successful_items__gt=0).order_by("-finished_at", "-started_at").first()
    last_news = RefreshRun.objects.filter(job_name="refresh_news", successful_items__gt=0).order_by("-finished_at", "-started_at").first()
    recent_errors = ProviderApiCall.objects.filter(success=False).order_by("-requested_at")[:10]
    from django.conf import settings

    return {
        "marketdata_primary": settings.MARKETDATA_PRIMARY_PROVIDER,
        "fallbacks": settings.MARKETDATA_FALLBACK_PROVIDERS,
        "last_successful_metrics_refresh": last_metrics.finished_at or last_metrics.started_at if last_metrics else None,
        "last_successful_price_refresh": last_price.finished_at or last_price.started_at if last_price else None,
        "last_constituent_refresh": last_constituent.finished_at or last_constituent.started_at if last_constituent else None,
        "last_news_refresh": last_news.finished_at or last_news.started_at if last_news else None,
        "recent_provider_errors": [
            {
                "provider": call.provider,
                "error_type": call.error_type,
                "message": call.error_message,
                "time": call.requested_at,
            }
            for call in recent_errors
        ],
    }


def price_value(bar):
    return bar.adjusted_close if bar.adjusted_close is not None else bar.close


def stock_returns(stock):
    bars = list(PriceBar.objects.filter(stock=stock).order_by("date"))
    if len(bars) < 2:
        return {"1D": None, "5D": None, "1M": None, "6M": None, "1Y": None, "3Y": None}
    latest = bars[-1]
    latest_value = price_value(latest)
    if not latest_value:
        return {"1D": None, "5D": None, "1M": None, "6M": None, "1Y": None, "3Y": None}

    def calc(days):
        target = latest.date - timedelta(days=days)
        prior = None
        for bar in reversed(bars):
            if bar.date <= target:
                prior = bar
                break
        if not prior or not price_value(prior):
            return None
        return float(((latest_value - price_value(prior)) / price_value(prior)) * Decimal("100"))

    return {"1D": calc(1), "5D": calc(5), "1M": calc(30), "6M": calc(182), "1Y": calc(365), "3Y": calc(1095)}


def sector_distribution(market_index):
    rows = (
        IndexConstituent.objects.filter(market_index=market_index, is_active=True)
        .values("sector")
        .annotate(count=Count("id"))
        .order_by("-count")
    )
    return [{"sector": row["sector"] or "Unknown", "count": row["count"]} for row in rows]
