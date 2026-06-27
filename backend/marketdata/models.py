from django.db import models


class TimestampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Market(TimestampedModel):
    name = models.CharField(max_length=120, unique=True)
    country = models.CharField(max_length=8)
    currency = models.CharField(max_length=8)
    timezone = models.CharField(max_length=64)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class MarketIndex(TimestampedModel):
    market = models.ForeignKey(Market, on_delete=models.CASCADE, related_name="indexes")
    symbol = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=120)
    provider_symbol = models.CharField(max_length=64)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.symbol


class Stock(TimestampedModel):
    symbol = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=255)
    exchange = models.CharField(max_length=64, blank=True)
    country = models.CharField(max_length=8)
    currency = models.CharField(max_length=8)
    sector = models.CharField(max_length=120, blank=True)
    industry = models.CharField(max_length=160, blank=True)
    market_cap = models.BigIntegerField(null=True, blank=True)
    isin = models.CharField(max_length=32, blank=True)
    provider = models.CharField(max_length=32, default="FMP")
    provider_id = models.CharField(max_length=120, blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.symbol


class IndexConstituent(TimestampedModel):
    market_index = models.ForeignKey(MarketIndex, on_delete=models.CASCADE, related_name="constituents")
    stock = models.ForeignKey(Stock, on_delete=models.CASCADE, related_name="index_memberships")
    weight = models.DecimalField(max_digits=12, decimal_places=6, null=True, blank=True)
    sector = models.CharField(max_length=120, blank=True)
    industry = models.CharField(max_length=160, blank=True)
    is_active = models.BooleanField(default=True)
    first_seen_at = models.DateTimeField()
    last_seen_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["market_index", "stock"], name="unique_index_stock")
        ]


class IndexCompositionChange(models.Model):
    ADDED = "ADDED"
    REMOVED = "REMOVED"
    CHANGE_TYPES = [(ADDED, "Added"), (REMOVED, "Removed")]

    market_index = models.ForeignKey(MarketIndex, on_delete=models.CASCADE, related_name="composition_changes")
    stock = models.ForeignKey(Stock, on_delete=models.CASCADE, related_name="composition_changes")
    change_type = models.CharField(max_length=16, choices=CHANGE_TYPES)
    detected_at = models.DateTimeField()
    source = models.CharField(max_length=32, default="FMP")
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-detected_at"]
        constraints = [
            models.UniqueConstraint(fields=["market_index", "stock", "change_type", "detected_at"], name="unique_composition_change_event")
        ]


class PriceBar(TimestampedModel):
    stock = models.ForeignKey(Stock, on_delete=models.CASCADE, related_name="price_bars")
    date = models.DateField()
    open = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True)
    high = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True)
    low = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True)
    close = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True)
    adjusted_close = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True)
    volume = models.BigIntegerField(null=True, blank=True)
    source = models.CharField(max_length=32, default="FMP")

    class Meta:
        ordering = ["date"]
        constraints = [
            models.UniqueConstraint(fields=["stock", "date", "source"], name="unique_stock_date_source")
        ]


class StockMetricSnapshot(TimestampedModel):
    stock = models.ForeignKey(Stock, on_delete=models.CASCADE, related_name="metric_snapshots")
    as_of_date = models.DateField()
    latest_price = models.DecimalField(max_digits=20, decimal_places=6, null=True, blank=True)
    ytd_return = models.DecimalField(max_digits=12, decimal_places=6, null=True, blank=True)
    pe_ratio = models.DecimalField(max_digits=20, decimal_places=6, null=True, blank=True)
    market_cap = models.DecimalField(max_digits=24, decimal_places=2, null=True, blank=True)
    source = models.CharField(max_length=64, default="fmp")
    provider_payload = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-as_of_date", "-updated_at"]
        constraints = [
            models.UniqueConstraint(fields=["stock", "as_of_date", "source"], name="unique_stock_metric_snapshot")
        ]


class ProviderApiCall(models.Model):
    provider = models.CharField(max_length=64)
    endpoint_name = models.CharField(max_length=120)
    symbol = models.CharField(max_length=32, blank=True)
    index_symbol = models.CharField(max_length=32, blank=True)
    status_code = models.IntegerField(null=True, blank=True)
    success = models.BooleanField(default=False)
    error_type = models.CharField(max_length=120, blank=True)
    error_message = models.TextField(blank=True)
    requested_at = models.DateTimeField(auto_now_add=True)
    duration_ms = models.IntegerField(null=True, blank=True)
    quota_cost = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["-requested_at"]


class RefreshRun(models.Model):
    STATUS_CHOICES = [
        ("RUNNING", "Running"),
        ("COMPLETED", "Completed"),
        ("PARTIAL", "Partial"),
        ("FAILED", "Failed"),
    ]

    job_name = models.CharField(max_length=120)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="RUNNING")
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    provider_primary = models.CharField(max_length=64, blank=True)
    provider_fallbacks = models.CharField(max_length=255, blank=True)
    total_items = models.PositiveIntegerField(default=0)
    processed_items = models.PositiveIntegerField(default=0)
    successful_items = models.PositiveIntegerField(default=0)
    failed_items = models.PositiveIntegerField(default=0)
    skipped_items = models.PositiveIntegerField(default=0)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-started_at"]


class RefreshItemStatus(models.Model):
    STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("RUNNING", "Running"),
        ("SUCCESS", "Success"),
        ("FAILED", "Failed"),
        ("SKIPPED", "Skipped"),
    ]

    refresh_run = models.ForeignKey(RefreshRun, on_delete=models.CASCADE, related_name="items")
    item_type = models.CharField(max_length=64)
    item_key = models.CharField(max_length=120)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="PENDING")
    provider_used = models.CharField(max_length=64, blank=True)
    error_type = models.CharField(max_length=120, blank=True)
    error_message = models.TextField(blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["refresh_run", "item_type", "item_key"], name="unique_refresh_item")
        ]
