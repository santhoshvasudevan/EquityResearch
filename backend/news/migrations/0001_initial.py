from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("marketdata", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="NewsArticle",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=500)),
                ("url", models.URLField(max_length=1000, unique=True)),
                ("source_name", models.CharField(max_length=160)),
                ("published_at", models.DateTimeField()),
                ("summary", models.TextField(blank=True)),
                ("raw_content", models.TextField(blank=True)),
                ("information_type", models.CharField(choices=[("CONFIRMED_COMPANY_EVENT", "Confirmed company event"), ("MARKET_NEWS", "Market news"), ("ANALYST_VIEW", "Analyst view"), ("SPECULATION", "Speculation"), ("EARNINGS", "Earnings"), ("REGULATORY", "Regulatory"), ("MACRO", "Macro"), ("LEGAL", "Legal"), ("M_AND_A", "M&A"), ("UNKNOWN", "Unknown")], default="UNKNOWN", max_length=40)),
                ("sentiment_label", models.CharField(choices=[("POSITIVE", "Positive"), ("NEGATIVE", "Negative"), ("NEUTRAL", "Neutral"), ("MIXED", "Mixed"), ("UNKNOWN", "Unknown")], default="UNKNOWN", max_length=16)),
                ("sentiment_score", models.DecimalField(blank=True, decimal_places=4, max_digits=8, null=True)),
                ("reliability_score", models.DecimalField(blank=True, decimal_places=4, max_digits=8, null=True)),
                ("provider", models.CharField(default="FMP", max_length=32)),
                ("provider_article_id", models.CharField(blank=True, max_length=255)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["-published_at"]},
        ),
        migrations.CreateModel(
            name="Watchlist",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=120, unique=True)),
                ("description", models.TextField(blank=True)),
                ("is_default", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
        ),
        migrations.CreateModel(
            name="StockNewsLink",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("relevance_score", models.DecimalField(blank=True, decimal_places=4, max_digits=8, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("article", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="stock_links", to="news.newsarticle")),
                ("stock", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="news_links", to="marketdata.stock")),
            ],
        ),
        migrations.CreateModel(
            name="WatchlistItem",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("stock", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="watchlist_items", to="marketdata.stock")),
                ("watchlist", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="items", to="news.watchlist")),
            ],
        ),
        migrations.AddConstraint(model_name="stocknewslink", constraint=models.UniqueConstraint(fields=("stock", "article"), name="unique_stock_article")),
        migrations.AddConstraint(model_name="watchlistitem", constraint=models.UniqueConstraint(fields=("watchlist", "stock"), name="unique_watchlist_stock")),
    ]
