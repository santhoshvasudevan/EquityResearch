from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("marketdata", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="ProviderApiCall",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("provider", models.CharField(max_length=64)),
                ("endpoint_name", models.CharField(max_length=120)),
                ("symbol", models.CharField(blank=True, max_length=32)),
                ("index_symbol", models.CharField(blank=True, max_length=32)),
                ("status_code", models.IntegerField(blank=True, null=True)),
                ("success", models.BooleanField(default=False)),
                ("error_type", models.CharField(blank=True, max_length=120)),
                ("error_message", models.TextField(blank=True)),
                ("requested_at", models.DateTimeField(auto_now_add=True)),
                ("duration_ms", models.IntegerField(blank=True, null=True)),
                ("quota_cost", models.PositiveIntegerField(default=1)),
            ],
            options={"ordering": ["-requested_at"]},
        ),
        migrations.CreateModel(
            name="RefreshRun",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("job_name", models.CharField(max_length=120)),
                ("status", models.CharField(choices=[("RUNNING", "Running"), ("COMPLETED", "Completed"), ("PARTIAL", "Partial"), ("FAILED", "Failed")], default="RUNNING", max_length=20)),
                ("started_at", models.DateTimeField(auto_now_add=True)),
                ("finished_at", models.DateTimeField(blank=True, null=True)),
                ("provider_primary", models.CharField(blank=True, max_length=64)),
                ("provider_fallbacks", models.CharField(blank=True, max_length=255)),
                ("total_items", models.PositiveIntegerField(default=0)),
                ("processed_items", models.PositiveIntegerField(default=0)),
                ("successful_items", models.PositiveIntegerField(default=0)),
                ("failed_items", models.PositiveIntegerField(default=0)),
                ("skipped_items", models.PositiveIntegerField(default=0)),
                ("notes", models.TextField(blank=True)),
            ],
            options={"ordering": ["-started_at"]},
        ),
        migrations.CreateModel(
            name="RefreshItemStatus",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("item_type", models.CharField(max_length=64)),
                ("item_key", models.CharField(max_length=120)),
                ("status", models.CharField(choices=[("PENDING", "Pending"), ("RUNNING", "Running"), ("SUCCESS", "Success"), ("FAILED", "Failed"), ("SKIPPED", "Skipped")], default="PENDING", max_length=20)),
                ("provider_used", models.CharField(blank=True, max_length=64)),
                ("error_type", models.CharField(blank=True, max_length=120)),
                ("error_message", models.TextField(blank=True)),
                ("started_at", models.DateTimeField(blank=True, null=True)),
                ("finished_at", models.DateTimeField(blank=True, null=True)),
                ("refresh_run", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="items", to="marketdata.refreshrun")),
            ],
            options={"ordering": ["id"]},
        ),
        migrations.AddConstraint(
            model_name="refreshitemstatus",
            constraint=models.UniqueConstraint(fields=("refresh_run", "item_type", "item_key"), name="unique_refresh_item"),
        ),
    ]
