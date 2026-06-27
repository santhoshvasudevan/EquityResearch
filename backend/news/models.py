from django.db import models

from marketdata.models import Stock


class NewsArticle(models.Model):
    INFORMATION_TYPES = [
        ("CONFIRMED_COMPANY_EVENT", "Confirmed company event"),
        ("MARKET_NEWS", "Market news"),
        ("ANALYST_VIEW", "Analyst view"),
        ("SPECULATION", "Speculation"),
        ("EARNINGS", "Earnings"),
        ("REGULATORY", "Regulatory"),
        ("MACRO", "Macro"),
        ("LEGAL", "Legal"),
        ("M_AND_A", "M&A"),
        ("UNKNOWN", "Unknown"),
    ]
    SENTIMENT_LABELS = [
        ("POSITIVE", "Positive"),
        ("NEGATIVE", "Negative"),
        ("NEUTRAL", "Neutral"),
        ("MIXED", "Mixed"),
        ("UNKNOWN", "Unknown"),
    ]

    title = models.CharField(max_length=500)
    url = models.URLField(max_length=1000, unique=True)
    source_name = models.CharField(max_length=160)
    published_at = models.DateTimeField()
    summary = models.TextField(blank=True)
    raw_content = models.TextField(blank=True)
    information_type = models.CharField(max_length=40, choices=INFORMATION_TYPES, default="UNKNOWN")
    sentiment_label = models.CharField(max_length=16, choices=SENTIMENT_LABELS, default="UNKNOWN")
    sentiment_score = models.DecimalField(max_digits=8, decimal_places=4, null=True, blank=True)
    reliability_score = models.DecimalField(max_digits=8, decimal_places=4, null=True, blank=True)
    provider = models.CharField(max_length=32, default="FMP")
    provider_article_id = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-published_at"]

    def __str__(self):
        return self.title


class StockNewsLink(models.Model):
    stock = models.ForeignKey(Stock, on_delete=models.CASCADE, related_name="news_links")
    article = models.ForeignKey(NewsArticle, on_delete=models.CASCADE, related_name="stock_links")
    relevance_score = models.DecimalField(max_digits=8, decimal_places=4, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["stock", "article"], name="unique_stock_article")
        ]


class Watchlist(models.Model):
    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class WatchlistItem(models.Model):
    watchlist = models.ForeignKey(Watchlist, on_delete=models.CASCADE, related_name="items")
    stock = models.ForeignKey(Stock, on_delete=models.CASCADE, related_name="watchlist_items")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["watchlist", "stock"], name="unique_watchlist_stock")
        ]
