from django.core.management.base import BaseCommand

from marketdata.services import seed_base_market
from news.services import default_watchlist


class Command(BaseCommand):
    help = "Seed the United States market, S&P 500 index, and default watchlist."

    def handle(self, *args, **options):
        market, index = seed_base_market()
        watchlist = default_watchlist()
        self.stdout.write(self.style.SUCCESS(f"Seeded {market.name}, {index.name}, and {watchlist.name} watchlist."))
