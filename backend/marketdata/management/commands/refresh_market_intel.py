from django.core.management import call_command
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Run the full idempotent market intelligence refresh."

    def add_arguments(self, parser):
        parser.add_argument("--provider", default="auto")
        parser.add_argument("--missing-only", action="store_true")
        parser.add_argument("--fail-fast", action="store_true")

    def handle(self, *args, **options):
        call_command("seed_markets")
        call_command("refresh_sp500_constituents", "--provider", options["provider"])
        metric_args = ["--provider", "fmp", "--limit", "50"]
        if options["missing_only"]:
            metric_args.append("--missing-only")
        if options["fail_fast"]:
            metric_args.append("--fail-fast")
        call_command("refresh_sp500_metrics", *metric_args)
        self.stdout.write(self.style.SUCCESS("Market intelligence refresh complete."))
