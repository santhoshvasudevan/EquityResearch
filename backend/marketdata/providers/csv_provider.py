import csv
from pathlib import Path

from django.conf import settings

from marketdata.exceptions import ProviderBadResponseError, ProviderUnsupportedCapabilityError

from .base import BaseMarketDataProvider


class CSVMarketDataProvider(BaseMarketDataProvider):
    name = "csv"

    def __init__(self, csv_path=None):
        self.csv_path = Path(csv_path or settings.SP500_CONSTITUENTS_CSV_PATH)

    def get_index_constituents(self, index_symbol: str):
        if index_symbol.upper() != "SP500":
            raise ProviderUnsupportedCapabilityError("CSV provider only supports SP500 constituents.")
        if not self.csv_path.exists():
            raise ProviderBadResponseError(f"CSV constituent file not found: {self.csv_path}")
        with self.csv_path.open(newline="") as handle:
            reader = csv.DictReader(handle)
            rows = []
            for row in reader:
                symbol = (row.get("symbol") or "").strip().upper()
                if not symbol:
                    continue
                rows.append(
                    {
                        "symbol": symbol,
                        "name": (row.get("name") or symbol).strip(),
                        "sector": (row.get("sector") or "").strip(),
                        "industry": (row.get("industry") or "").strip(),
                        "exchange": (row.get("exchange") or "").strip(),
                        "currency": (row.get("currency") or "USD").strip(),
                        "country": (row.get("country") or "USA").strip(),
                    }
                )
        return rows

    def get_company_profile(self, symbol: str):
        raise ProviderUnsupportedCapabilityError("CSV provider does not support company profiles.")

    def get_daily_prices(self, symbol: str, start_date, end_date):
        raise ProviderUnsupportedCapabilityError("CSV provider does not support daily prices.")

    def get_latest_quote(self, symbol: str):
        raise ProviderUnsupportedCapabilityError("CSV provider does not support latest quotes.")

    def get_stock_metric_snapshot(self, symbol: str):
        raise ProviderUnsupportedCapabilityError("CSV provider does not support metric snapshots.")
