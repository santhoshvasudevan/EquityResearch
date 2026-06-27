from rest_framework import serializers

from marketdata.models import IndexCompositionChange, IndexConstituent, PriceBar, Stock
from news.models import NewsArticle, Watchlist, WatchlistItem


class NewsArticleSerializer(serializers.ModelSerializer):
    related_tickers = serializers.SerializerMethodField()

    class Meta:
        model = NewsArticle
        fields = [
            "title",
            "url",
            "source_name",
            "published_at",
            "summary",
            "information_type",
            "sentiment_label",
            "sentiment_score",
            "reliability_score",
            "provider",
            "related_tickers",
        ]

    def get_related_tickers(self, obj):
        return [link.stock.symbol for link in obj.stock_links.select_related("stock").all()]


class PriceBarSerializer(serializers.ModelSerializer):
    class Meta:
        model = PriceBar
        fields = ["date", "open", "high", "low", "close", "adjusted_close", "volume", "source"]


class CompositionChangeSerializer(serializers.ModelSerializer):
    symbol = serializers.CharField(source="stock.symbol")
    company = serializers.CharField(source="stock.name")

    class Meta:
        model = IndexCompositionChange
        fields = ["symbol", "company", "change_type", "detected_at", "source", "notes"]


class WatchlistItemSerializer(serializers.ModelSerializer):
    symbol = serializers.CharField(source="stock.symbol")
    name = serializers.CharField(source="stock.name")
    sector = serializers.CharField(source="stock.sector")

    class Meta:
        model = WatchlistItem
        fields = ["symbol", "name", "sector", "created_at"]


class WatchlistSerializer(serializers.ModelSerializer):
    items = WatchlistItemSerializer(many=True)

    class Meta:
        model = Watchlist
        fields = ["name", "description", "is_default", "items"]


class ConstituentSerializer(serializers.ModelSerializer):
    symbol = serializers.CharField(source="stock.symbol")
    name = serializers.CharField(source="stock.name")
    latest_close = serializers.SerializerMethodField()
    one_day_return = serializers.SerializerMethodField()
    five_day_return = serializers.SerializerMethodField()
    one_month_return = serializers.SerializerMethodField()
    latest_news_count = serializers.SerializerMethodField()

    class Meta:
        model = IndexConstituent
        fields = [
            "symbol",
            "name",
            "sector",
            "industry",
            "latest_close",
            "one_day_return",
            "five_day_return",
            "one_month_return",
            "latest_news_count",
        ]

    def _returns(self, obj):
        return self.context["returns"].get(obj.stock_id, {})

    def get_latest_close(self, obj):
        bar = self.context["latest_bars"].get(obj.stock_id)
        return bar.adjusted_close or bar.close if bar else None

    def get_one_day_return(self, obj):
        return self._returns(obj).get("1D")

    def get_five_day_return(self, obj):
        return self._returns(obj).get("5D")

    def get_one_month_return(self, obj):
        return self._returns(obj).get("1M")

    def get_latest_news_count(self, obj):
        return self.context["news_counts"].get(obj.stock_id, 0)


class StockSerializer(serializers.ModelSerializer):
    latest_price = serializers.SerializerMethodField()

    class Meta:
        model = Stock
        fields = ["symbol", "name", "sector", "industry", "country", "currency", "exchange", "market_cap", "latest_price"]

    def get_latest_price(self, obj):
        bar = obj.price_bars.order_by("-date").first()
        return bar.adjusted_close or bar.close if bar else None
