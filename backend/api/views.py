from django.db.models import Count
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from marketdata.models import IndexCompositionChange, IndexConstituent, MarketIndex, PriceBar, Stock
from marketdata.services import (
    latest_metric_snapshot,
    latest_metric_snapshots_for_stock_ids,
    metric_row,
    metrics_coverage,
    provider_status,
    ranked_metric_rows,
    sector_distribution,
    stock_returns,
)
from news.models import NewsArticle, Watchlist, WatchlistItem

from .serializers import (
    CompositionChangeSerializer,
    ConstituentSerializer,
    NewsArticleSerializer,
    PriceBarSerializer,
    StockSerializer,
    WatchlistSerializer,
)


def get_index(symbol="SP500"):
    return MarketIndex.objects.select_related("market").get(symbol=symbol.upper())


def latest_bar_map(stocks):
    result = {}
    for stock in stocks:
        bar = PriceBar.objects.filter(stock=stock).order_by("-date").first()
        if bar:
            result[stock.id] = bar
    return result


def news_queryset():
    return NewsArticle.objects.prefetch_related("stock_links__stock").all()


def serialize_metric_value(value):
    return float(value) if value is not None else None


def serialize_metric_row(row):
    return {
        **row,
        "latest_price": serialize_metric_value(row["latest_price"]),
        "ytd_return": serialize_metric_value(row["ytd_return"]),
        "pe_ratio": serialize_metric_value(row["pe_ratio"]),
        "market_cap": serialize_metric_value(row["market_cap"]),
        "last_refreshed_at": row["last_refreshed_at"],
    }


@api_view(["GET"])
def dashboard(request):
    market_index = get_index("SP500")
    constituents = IndexConstituent.objects.filter(market_index=market_index, is_active=True).select_related("stock")
    data = {
        "market": market_index.market.name,
        "index": market_index.name,
        "active_constituents": constituents.count(),
        "metrics_coverage": metrics_coverage(market_index),
        "top_ytd_winners": [serialize_metric_row(row) for row in ranked_metric_rows(market_index, "ytd_return", True, 10)],
        "top_ytd_losers": [serialize_metric_row(row) for row in ranked_metric_rows(market_index, "ytd_return", False, 10)],
        "lowest_pe_stocks": [serialize_metric_row(row) for row in ranked_metric_rows(market_index, "pe_ratio", False, 10, positive_only=True)],
        "highest_pe_stocks": [serialize_metric_row(row) for row in ranked_metric_rows(market_index, "pe_ratio", True, 10, positive_only=True)],
        "sector_distribution": sector_distribution(market_index),
        "provider_status": provider_status(),
    }
    return Response(data)


@api_view(["GET"])
def index_metrics(request, symbol):
    market_index = get_index(symbol)
    constituents = IndexConstituent.objects.filter(market_index=market_index, is_active=True).select_related("stock")
    sector = request.query_params.get("sector")
    search = request.query_params.get("search")
    if sector:
        constituents = constituents.filter(stock__sector=sector) | constituents.filter(sector=sector)
    if search:
        constituents = constituents.filter(stock__symbol__icontains=search) | constituents.filter(stock__name__icontains=search)

    latest = latest_metric_snapshots_for_stock_ids(list(constituents.values_list("stock_id", flat=True)))
    rows = [metric_row(constituent, latest.get(constituent.stock_id)) for constituent in constituents]
    sort = request.query_params.get("sort", "ytd_return")
    order = request.query_params.get("order", "desc")
    allowed = {"symbol", "name", "sector", "ytd_return", "pe_ratio", "market_cap", "latest_price", "last_refreshed_at"}
    sort = sort if sort in allowed else "ytd_return"
    reverse = order != "asc"
    rows_with_values = [row for row in rows if row[sort] is not None]
    rows_without_values = [row for row in rows if row[sort] is None]
    rows_with_values.sort(key=lambda row: row[sort] if sort not in {"symbol", "name", "sector"} else (row[sort] or ""), reverse=reverse)
    rows = rows_with_values + rows_without_values
    offset = max(int(request.query_params.get("offset", 0)), 0)
    limit = min(int(request.query_params.get("limit", 200)), 500)
    page = rows[offset : offset + limit]
    as_of_values = [row["last_refreshed_at"] for row in rows if row["last_refreshed_at"]]
    return Response(
        {
            "index": market_index.name,
            "as_of": max(as_of_values).date() if as_of_values else None,
            "count": len(rows),
            "results": [serialize_metric_row(row) for row in page],
        }
    )


@api_view(["GET"])
def index_constituents(request, symbol):
    market_index = get_index(symbol)
    qs = IndexConstituent.objects.filter(market_index=market_index, is_active=True).select_related("stock").order_by("stock__symbol")
    sector = request.query_params.get("sector")
    search = request.query_params.get("search")
    information_type = request.query_params.get("information_type")
    if sector:
        qs = qs.filter(sector=sector)
    if search:
        qs = qs.filter(stock__symbol__icontains=search) | qs.filter(stock__name__icontains=search)
    if information_type:
        qs = qs.filter(stock__news_links__article__information_type=information_type).distinct()
    stocks = [c.stock for c in qs]
    context = {
        "latest_bars": latest_bar_map(stocks),
        "returns": {stock.id: stock_returns(stock) for stock in stocks},
        "news_counts": dict(NewsArticle.objects.filter(stock_links__stock__in=stocks).values_list("stock_links__stock").annotate(count=Count("id"))),
    }
    return Response(ConstituentSerializer(qs, many=True, context=context).data)


@api_view(["GET"])
def stock_detail(request, symbol):
    stock = Stock.objects.get(symbol=symbol.upper())
    data = StockSerializer(stock).data
    snapshot = latest_metric_snapshot(stock)
    data["latest_price"] = serialize_metric_value(snapshot.latest_price) if snapshot else None
    data["ytd_return"] = serialize_metric_value(snapshot.ytd_return) if snapshot else None
    data["pe_ratio"] = serialize_metric_value(snapshot.pe_ratio) if snapshot else None
    data["market_cap"] = serialize_metric_value(snapshot.market_cap) if snapshot and snapshot.market_cap is not None else stock.market_cap
    data["source"] = snapshot.source if snapshot else ""
    data["last_refreshed_at"] = snapshot.updated_at if snapshot else None
    data["returns"] = stock_returns(stock)
    data["latest_news"] = []
    return Response(data)


@api_view(["GET"])
def stock_prices(request, symbol):
    stock = Stock.objects.get(symbol=symbol.upper())
    bars = PriceBar.objects.filter(stock=stock).order_by("date")
    return Response(PriceBarSerializer(bars, many=True).data)


@api_view(["GET"])
def stock_news(request, symbol):
    stock = Stock.objects.get(symbol=symbol.upper())
    articles = news_queryset().filter(stock_links__stock=stock)
    return Response(NewsArticleSerializer(articles, many=True).data)


@api_view(["GET"])
def top_news(request):
    qs = news_queryset()
    if request.query_params.get("information_type"):
        qs = qs.filter(information_type=request.query_params["information_type"])
    if request.query_params.get("sentiment"):
        qs = qs.filter(sentiment_label=request.query_params["sentiment"].upper())
    if request.query_params.get("symbol"):
        qs = qs.filter(stock_links__stock__symbol=request.query_params["symbol"].upper())
    limit = min(int(request.query_params.get("limit", 50)), 200)
    return Response(NewsArticleSerializer(qs[:limit], many=True).data)


@api_view(["GET"])
def composition_changes(request, symbol):
    market_index = get_index(symbol)
    qs = IndexCompositionChange.objects.filter(market_index=market_index).select_related("stock")[:50]
    return Response(CompositionChangeSerializer(qs, many=True).data)


@api_view(["GET", "POST", "DELETE"])
def watchlist(request):
    watchlist_obj, _ = Watchlist.objects.get_or_create(name="Default", defaults={"is_default": True, "description": "Default market intelligence watchlist."})
    if request.method == "GET":
        return Response(WatchlistSerializer(watchlist_obj).data)
    symbol = (request.data.get("symbol") or "").upper()
    if not symbol:
        return Response({"detail": "symbol is required"}, status=status.HTTP_400_BAD_REQUEST)
    stock = Stock.objects.filter(symbol=symbol).first()
    if not stock:
        return Response({"detail": "Unknown stock symbol. Refresh constituents first."}, status=status.HTTP_404_NOT_FOUND)
    if request.method == "POST":
        WatchlistItem.objects.get_or_create(watchlist=watchlist_obj, stock=stock)
    if request.method == "DELETE":
        WatchlistItem.objects.filter(watchlist=watchlist_obj, stock=stock).delete()
    return Response(WatchlistSerializer(watchlist_obj).data)
