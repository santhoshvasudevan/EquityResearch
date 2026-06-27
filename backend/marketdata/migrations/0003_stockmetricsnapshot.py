from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("marketdata", "0002_providerapicall_refreshrun_refreshitemstatus"),
    ]

    operations = [
        migrations.CreateModel(
            name="StockMetricSnapshot",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("as_of_date", models.DateField()),
                ("latest_price", models.DecimalField(blank=True, decimal_places=6, max_digits=20, null=True)),
                ("ytd_return", models.DecimalField(blank=True, decimal_places=6, max_digits=12, null=True)),
                ("pe_ratio", models.DecimalField(blank=True, decimal_places=6, max_digits=20, null=True)),
                ("market_cap", models.DecimalField(blank=True, decimal_places=2, max_digits=24, null=True)),
                ("source", models.CharField(default="fmp", max_length=64)),
                ("provider_payload", models.JSONField(blank=True, default=dict)),
                ("stock", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="metric_snapshots", to="marketdata.stock")),
            ],
            options={"ordering": ["-as_of_date", "-updated_at"]},
        ),
        migrations.AddConstraint(
            model_name="stockmetricsnapshot",
            constraint=models.UniqueConstraint(fields=("stock", "as_of_date", "source"), name="unique_stock_metric_snapshot"),
        ),
    ]
