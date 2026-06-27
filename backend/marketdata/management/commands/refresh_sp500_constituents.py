from django.conf import settings
from django.core.management.base import BaseCommand

from marketdata.services import finish_refresh_run, mark_refresh_item, refresh_constituents_with_fallback, start_refresh_run


class Command(BaseCommand):
    help = "Refresh current S&P 500 constituents from the active provider."

    def add_arguments(self, parser):
        parser.add_argument("--provider", default="auto")
        parser.add_argument("--csv-path", default=None)
        parser.add_argument("--fail-fast", action="store_true")

    def handle(self, *args, **options):
        run = start_refresh_run(
            "refresh_sp500_constituents",
            provider_primary=settings.MARKETDATA_PRIMARY_PROVIDER,
            provider_fallbacks=",".join(settings.MARKETDATA_FALLBACK_PROVIDERS),
            total_items=1,
        )
        try:
            summary = refresh_constituents_with_fallback(options["provider"], options["csv_path"], options["fail_fast"])
            status = "FAILED" if summary.get("errors") else "SUCCESS"
            mark_refresh_item(run, "index", "SP500", status, error=Exception("; ".join(summary.get("errors", []))) if summary.get("errors") else None)
        except Exception as exc:
            mark_refresh_item(run, "index", "SP500", "FAILED", error=exc)
            if options["fail_fast"]:
                raise
            summary = {"active_constituents": 0, "added": 0, "removed": 0, "updated": 0, "errors": [str(exc)]}
        finish_refresh_run(run)
        self.stdout.write(self.style.SUCCESS("S&P 500 refresh complete"))
        self.stdout.write(f"Active constituents: {summary['active_constituents']}")
        self.stdout.write(f"Added: {summary['added']}")
        self.stdout.write(f"Removed: {summary['removed']}")
        self.stdout.write(f"Updated: {summary['updated']}")
        for error in summary.get("errors", []):
            self.stdout.write(self.style.WARNING(error))
