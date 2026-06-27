from datetime import date
from decimal import Decimal, InvalidOperation
from time import monotonic

import requests
from django.conf import settings

from marketdata.exceptions import ProviderBadResponseError, ProviderQuotaExceededError, ProviderRateLimitError, ProviderUnavailableError, ProviderUnsupportedCapabilityError
from marketdata.models import ProviderApiCall

from .base import BaseMarketDataProvider


class AlphaVantageProvider(BaseMarketDataProvider):
    name = "alphavantage"

    def __init__(self, api_key=None, base_url=None, timeout=30):
        self.api_key = api_key or settings.ALPHAVANTAGE_API_KEY
        self.base_url = base_url or "https://www.alphavantage.co/query"
        self.timeout = timeout

    def get_index_constituents(self, index_symbol: str):
        raise ProviderUnsupportedCapabilityError("Alpha Vantage does not support S&P 500 constituents in this app.")

    def get_company_profile(self, symbol: str):
        data = self._get({"function": "OVERVIEW", "symbol": symbol}, "company_profile", symbol=symbol.upper())
        if not data or "Symbol" not in data:
            return None
        return {
            "symbol": data.get("Symbol", "").upper(),
            "name": data.get("Name") or symbol.upper(),
            "exchange": data.get("Exchange") or "",
            "country": data.get("Country") or "USA",
            "currency": data.get("Currency") or "USD",
            "sector": data.get("Sector") or "",
            "industry": data.get("Industry") or "",
            "market_cap": self._int_or_none(data.get("MarketCapitalization")),
            "isin": "",
        }

    def get_daily_prices(self, symbol: str, start_date, end_date):
        data = self._get(
            {"function": "TIME_SERIES_DAILY_ADJUSTED", "symbol": symbol, "outputsize": "full"},
            "daily_prices",
            symbol=symbol.upper(),
        )
        series = data.get("Time Series (Daily)")
        if not isinstance(series, dict):
            raise ProviderBadResponseError("Alpha Vantage response missing Time Series (Daily).")
        rows = []
        for raw_date, values in series.items():
            parsed_date = date.fromisoformat(raw_date)
            if start_date and parsed_date < start_date:
                continue
            if end_date and parsed_date > end_date:
                continue
            rows.append(
                {
                    "symbol": symbol.upper(),
                    "date": parsed_date,
                    "open": self._decimal(values.get("1. open")),
                    "high": self._decimal(values.get("2. high")),
                    "low": self._decimal(values.get("3. low")),
                    "close": self._decimal(values.get("4. close")),
                    "adjusted_close": self._decimal(values.get("5. adjusted close")),
                    "volume": self._int_or_none(values.get("6. volume")),
                    "source": self.name,
                }
            )
        return sorted(rows, key=lambda row: row["date"])

    def get_latest_quote(self, symbol: str):
        data = self._get({"function": "GLOBAL_QUOTE", "symbol": symbol}, "latest_quote", symbol=symbol.upper())
        quote = data.get("Global Quote")
        if not quote:
            return None
        return {"symbol": symbol.upper(), "price": self._decimal(quote.get("05. price"))}

    def get_stock_metric_snapshot(self, symbol: str):
        raise ProviderUnsupportedCapabilityError("Alpha Vantage is not used for bulk MVP metric snapshots.")

    def _get(self, params, endpoint_name, symbol=""):
        started = monotonic()
        if not self.api_key or self.api_key == "replace-with-alpha-vantage-key":
            raise ProviderUnavailableError("ALPHAVANTAGE_API_KEY is required for Alpha Vantage refreshes.")
        response = None
        try:
            response = requests.get(self.base_url, params={**params, "apikey": self.api_key}, timeout=self.timeout)
            if response.status_code == 429:
                raise ProviderRateLimitError("Alpha Vantage HTTP rate limit reached.")
            response.raise_for_status()
            data = response.json()
            self._raise_for_api_message(data)
            self._log_call(endpoint_name, symbol, response.status_code, True, "", "", started)
            return data
        except (ProviderRateLimitError, ProviderQuotaExceededError, ProviderBadResponseError) as exc:
            self._log_call(endpoint_name, symbol, getattr(response, "status_code", None), False, type(exc).__name__, str(exc), started)
            raise
        except requests.Timeout as exc:
            error = ProviderUnavailableError("Alpha Vantage timeout.")
            self._log_call(endpoint_name, symbol, None, False, type(error).__name__, str(error), started)
            raise error from exc
        except requests.RequestException as exc:
            error = ProviderUnavailableError(f"Alpha Vantage network error: {exc}")
            self._log_call(endpoint_name, symbol, getattr(response, "status_code", None), False, type(error).__name__, str(error), started)
            raise error from exc
        except ValueError as exc:
            error = ProviderBadResponseError("Alpha Vantage returned malformed JSON.")
            self._log_call(endpoint_name, symbol, getattr(response, "status_code", None), False, type(error).__name__, str(error), started)
            raise error from exc

    def _raise_for_api_message(self, data):
        if "Note" in data:
            raise ProviderRateLimitError(data["Note"])
        if "Information" in data and "rate limit" in data["Information"].lower():
            raise ProviderRateLimitError(data["Information"])
        if "Information" in data:
            raise ProviderQuotaExceededError(data["Information"])
        if "Error Message" in data:
            raise ProviderBadResponseError(data["Error Message"])

    def _log_call(self, endpoint_name, symbol, status_code, success, error_type, error_message, started):
        if not getattr(settings, "ENABLE_API_CALL_LOGGING", True):
            return
        ProviderApiCall.objects.create(
            provider=self.name,
            endpoint_name=endpoint_name,
            symbol=symbol or "",
            status_code=status_code,
            success=success,
            error_type=error_type or "",
            error_message=(error_message or "")[:1000],
            duration_ms=int((monotonic() - started) * 1000),
        )

    @staticmethod
    def _decimal(value):
        try:
            return Decimal(str(value))
        except (InvalidOperation, TypeError):
            return None

    @staticmethod
    def _int_or_none(value):
        try:
            return int(value)
        except (TypeError, ValueError):
            return None
