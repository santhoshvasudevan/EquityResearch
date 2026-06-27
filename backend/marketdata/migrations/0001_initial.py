from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Market",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("name", models.CharField(max_length=120, unique=True)),
                ("country", models.CharField(max_length=8)),
                ("currency", models.CharField(max_length=8)),
                ("timezone", models.CharField(max_length=64)),
                ("is_active", models.BooleanField(default=True)),
            ],
        ),
        migrations.CreateModel(
            name="Stock",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("symbol", models.CharField(max_length=32, unique=True)),
                ("name", models.CharField(max_length=255)),
                ("exchange", models.CharField(blank=True, max_length=64)),
                ("country", models.CharField(max_length=8)),
                ("currency", models.CharField(max_length=8)),
                ("sector", models.CharField(blank=True, max_length=120)),
                ("industry", models.CharField(blank=True, max_length=160)),
                ("market_cap", models.BigIntegerField(blank=True, null=True)),
                ("isin", models.CharField(blank=True, max_length=32)),
                ("provider", models.CharField(default="FMP", max_length=32)),
                ("provider_id", models.CharField(blank=True, max_length=120)),
                ("is_active", models.BooleanField(default=True)),
            ],
        ),
        migrations.CreateModel(
            name="MarketIndex",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("symbol", models.CharField(max_length=32, unique=True)),
                ("name", models.CharField(max_length=120)),
                ("provider_symbol", models.CharField(max_length=64)),
                ("description", models.TextField(blank=True)),
                ("is_active", models.BooleanField(default=True)),
                ("market", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="indexes", to="marketdata.market")),
            ],
        ),
        migrations.CreateModel(
            name="IndexCompositionChange",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("change_type", models.CharField(choices=[("ADDED", "Added"), ("REMOVED", "Removed")], max_length=16)),
                ("detected_at", models.DateTimeField()),
                ("source", models.CharField(default="FMP", max_length=32)),
                ("notes", models.TextField(blank=True)),
                ("market_index", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="composition_changes", to="marketdata.marketindex")),
                ("stock", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="composition_changes", to="marketdata.stock")),
            ],
            options={"ordering": ["-detected_at"]},
        ),
        migrations.CreateModel(
            name="IndexConstituent",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("weight", models.DecimalField(blank=True, decimal_places=6, max_digits=12, null=True)),
                ("sector", models.CharField(blank=True, max_length=120)),
                ("industry", models.CharField(blank=True, max_length=160)),
                ("is_active", models.BooleanField(default=True)),
                ("first_seen_at", models.DateTimeField()),
                ("last_seen_at", models.DateTimeField()),
                ("market_index", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="constituents", to="marketdata.marketindex")),
                ("stock", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="index_memberships", to="marketdata.stock")),
            ],
        ),
        migrations.CreateModel(
            name="PriceBar",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("date", models.DateField()),
                ("open", models.DecimalField(blank=True, decimal_places=4, max_digits=14, null=True)),
                ("high", models.DecimalField(blank=True, decimal_places=4, max_digits=14, null=True)),
                ("low", models.DecimalField(blank=True, decimal_places=4, max_digits=14, null=True)),
                ("close", models.DecimalField(blank=True, decimal_places=4, max_digits=14, null=True)),
                ("adjusted_close", models.DecimalField(blank=True, decimal_places=4, max_digits=14, null=True)),
                ("volume", models.BigIntegerField(blank=True, null=True)),
                ("source", models.CharField(default="FMP", max_length=32)),
                ("stock", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="price_bars", to="marketdata.stock")),
            ],
            options={"ordering": ["date"]},
        ),
        migrations.AddConstraint(model_name="indexconstituent", constraint=models.UniqueConstraint(fields=("market_index", "stock"), name="unique_index_stock")),
        migrations.AddConstraint(model_name="indexcompositionchange", constraint=models.UniqueConstraint(fields=("market_index", "stock", "change_type", "detected_at"), name="unique_composition_change_event")),
        migrations.AddConstraint(model_name="pricebar", constraint=models.UniqueConstraint(fields=("stock", "date", "source"), name="unique_stock_date_source")),
    ]
