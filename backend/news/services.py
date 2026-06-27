from django.utils import timezone

from marketdata.models import Stock

from .classification import classify_information_type, classify_sentiment
from .models import NewsArticle, StockNewsLink, Watchlist, WatchlistItem


def default_watchlist():
    watchlist, _ = Watchlist.objects.get_or_create(
        name="Default",
        defaults={"description": "Default market intelligence watchlist.", "is_default": True},
    )
    return watchlist


def upsert_article(article, provider_name="FMP"):
    if not article.get("url") or not article.get("published_at"):
        return None
    info_type = classify_information_type(article.get("title", ""), article.get("summary", ""))
    sentiment = classify_sentiment(article.get("title", ""), article.get("summary", ""), article.get("sentiment_label"))
    saved, _ = NewsArticle.objects.update_or_create(
        url=article["url"],
        defaults={
            "title": article.get("title") or "",
            "source_name": article.get("source_name") or provider_name,
            "published_at": article.get("published_at") or timezone.now(),
            "summary": article.get("summary") or "",
            "raw_content": article.get("raw_content") or "",
            "information_type": info_type,
            "sentiment_label": sentiment,
            "sentiment_score": article.get("sentiment_score"),
            "provider": provider_name,
            "provider_article_id": article.get("provider_article_id") or "",
        },
    )
    for symbol in article.get("tickers", []):
        stock = Stock.objects.filter(symbol=symbol).first()
        if stock:
            StockNewsLink.objects.get_or_create(stock=stock, article=saved, defaults={"relevance_score": 1})
    return saved


def refresh_news(provider, symbols=None, market_limit=100):
    seen_urls = set()
    saved = 0
    for article in provider.get_market_news(limit=market_limit):
        saved_article = upsert_article(article, provider.name)
        if saved_article and saved_article.url not in seen_urls:
            seen_urls.add(saved_article.url)
            saved += 1
    for symbol in symbols or []:
        for article in provider.get_stock_news(symbol, limit=50):
            article.setdefault("tickers", [])
            if symbol not in article["tickers"]:
                article["tickers"].append(symbol)
            saved_article = upsert_article(article, provider.name)
            if saved_article and saved_article.url not in seen_urls:
                seen_urls.add(saved_article.url)
                saved += 1
    return saved
