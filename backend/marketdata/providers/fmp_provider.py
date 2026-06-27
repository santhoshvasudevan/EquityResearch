from datetime import date
from decimal import Decimal, InvalidOperation
from time import monotonic

import requests
from django.conf import settings
from django.utils import timezone

from marketdata.exceptions import (
    ProviderBadResponseError,
    ProviderQuotaExceededError,
    ProviderRateLimitError,
    ProviderUnavailableError,
)
from marketdata.models import ProviderApiCall

from .base import BaseMarketDataProvider


class FMPMarketDataProvider(BaseMarketDataProvider):
    name = "fmp"

    def __init__(self, api_key=None, base_url=None, timeout=30):
        self.api_key = api_key or settings.FMP_API_KEY
        self.base_url = (base_url or settings.FMP_BASE_URL).rstrip("/")
        self.timeout = timeout

    def _get(self, path, params=None, endpoint_name=None, symbol="", index_symbol=""):
        started = monotonic()
        if not self.api_key or self.api_key == "replace-with-your-fmp-api-key":
            raise ProviderUnavailableError("FMP_API_KEY is required for live data refreshes.")
        merged = {**(params or {}), "apikey": self.api_key}
        error = None
        response = None
        try:
            response = requests.get(f"{self.base_url}{path}", params=merged, timeout=self.timeout)
            if not response.ok:
                message = self._error_message(response)
                if response.status_code == 429:
                    error = ProviderRateLimitError(f"FMP rate limit reached for {path}. {message}".strip())
                elif response.status_code == 403 and "Limit Reach" in message:
                    error = ProviderQuotaExceededError(f"FMP quota exceeded for {path}. {message}".strip())
                elif response.status_code == 403:
                    error = ProviderUnavailableError(f"FMP forbidden for {path}. Check endpoint availability and plan permissions. {message}".strip())
                else:
                    error = ProviderUnavailableError(f"FMP request failed for {path}: HTTP {response.status_code}. {message}".strip())
                raise error
            data = response.json()
            self._log_call(endpoint_name or path, symbol, index_symbol, response.status_code, True, "", "", started)
            return data
        except requests.Timeout as exc:
            error = ProviderUnavailableError(f"FMP timeout for {path}.")
            self._log_call(endpoint_name or path, symbol, index_symbol, None, False, type(error).__name__, str(error), started)
            raise error from exc
        except requests.RequestException as exc:
            error = ProviderUnavailableError(f"FMP network error for {path}: {exc}")
            self._log_call(endpoint_name or path, symbol, index_symbol, getattr(response, "status_code", None), False, type(error).__name__, str(error), started)
            raise error from exc
        except ValueError as exc:
            error = ProviderBadResponseError(f"FMP returned malformed JSON for {path}.")
            self._log_call(endpoint_name or path, symbol, index_symbol, getattr(response, "status_code", None), False, type(error).__name__, str(error), started)
            raise error from exc
        except Exception as exc:
            if error is None:
                error = exc
            self._log_call(endpoint_name or path, symbol, index_symbol, getattr(response, "status_code", None), False, type(error).__name__, str(error), started)
            raise

    @staticmethod
    def _error_message(response):
        try:
            return response.json().get("Error Message", "") or response.json().get("Note", "")
        except ValueError:
            return response.text[:300]

    def _log_call(self, endpoint_name, symbol, index_symbol, status_code, success, error_type, error_message, started):
        if not getattr(settings, "ENABLE_API_CALL_LOGGING", True):
            return
        ProviderApiCall.objects.create(
            provider=self.name,
            endpoint_name=endpoint_name,
            symbol=symbol or "",
            index_symbol=index_symbol or "",
            status_code=status_code,
            success=success,
            error_type=error_type or "",
            error_message=(error_message or "")[:1000],
            duration_ms=int((monotonic() - started) * 1000),
        )

    def get_index_constituents(self, index_symbol: str):
        if index_symbol.upper() != "SP500":
            raise ProviderBadResponseError(f"FMP index constituents not configured for {index_symbol}.")
        rows = self._get("/sp500-constituent", endpoint_name="index_constituents", index_symbol=index_symbol.upper())
        return [self.parse_constituent(row) for row in rows]

    def get_company_profile(self, symbol):
        rows = self._get("/profile", {"symbol": symbol}, endpoint_name="company_profile", symbol=symbol.upper())
        return self.parse_profile(rows[0]) if rows else {}

    def get_daily_prices(self, symbol, start_date=None, end_date=None):
        params = {"symbol": symbol}
        if start_date:
            params["from"] = start_date.isoformat() if isinstance(start_date, date) else start_date
        if end_date:
            params["to"] = end_date.isoformat() if isinstance(end_date, date) else end_date
        data = self._get("/historical-price-eod/full", params, endpoint_name="daily_prices", symbol=symbol.upper())
        rows = data.get("historical", []) if isinstance(data, dict) else data
        return [self.parse_price_bar(row) for row in rows]

    def get_latest_quote(self, symbol):
        rows = self._get("/quote", {"symbol": symbol}, endpoint_name="latest_quote", symbol=symbol.upper())
        return rows[0] if rows else None

    def get_stock_metric_snapshot(self, symbol: str):
        rows = self._get("/quote", {"symbol": symbol}, endpoint_name="metric_snapshot", symbol=symbol.upper())
        if not rows:
            raise ProviderBadResponseError(f"FMP returned no quote metrics for {symbol}.")
        return self.parse_metric_snapshot(rows[0])

    def get_stock_metric_snapshots(self, symbols: list[str]):
        if not symbols:
            return []
        rows = self._get("/quote", {"symbol": ",".join(symbols)}, endpoint_name="metric_snapshot")
        if not isinstance(rows, list):
            raise ProviderBadResponseError("FMP metric snapshot response was not a list.")
        return [self.parse_metric_snapshot(row) for row in rows]

    @staticmethod
    def parse_constituent(row):
        return {
            "symbol": row.get("symbol", "").upper(),
            "name": row.get("name") or row.get("companyName") or "",
            "sector": row.get("sector") or "",
            "industry": row.get("subSector") or row.get("industry") or "",
            "exchange": row.get("exchangeShortName") or row.get("exchange") or "",
            "country": "USA",
            "currency": "USD",
            "provider_id": row.get("cik") or "",
        }

    @staticmethod
    def parse_profile(row):
        return {
            "symbol": row.get("symbol", "").upper(),
            "name": row.get("companyName") or row.get("name") or "",
            "exchange": row.get("exchangeShortName") or row.get("exchange") or row.get("exchangeFullName") or "",
            "country": row.get("country") or "USA",
            "currency": row.get("currency") or "USD",
            "sector": row.get("sector") or "",
            "industry": row.get("industry") or "",
            "market_cap": row.get("mktCap") or row.get("marketCap"),
            "isin": row.get("isin") or "",
        }

    @staticmethod
    def parse_price_bar(row):
        return {
            "date": row.get("date"),
            "open": row.get("open"),
            "high": row.get("high"),
            "low": row.get("low"),
            "close": row.get("close"),
            "adjusted_close": row.get("adjClose") or row.get("adjusted_close") or row.get("close"),
            "volume": row.get("volume"),
        }

    @classmethod
    def parse_metric_snapshot(cls, row):
        symbol = (row.get("symbol") or "").upper()
        ytd_raw = (
            row.get("ytdReturn")
            or row.get("yearToDateReturn")
            or row.get("returnYTD")
            or row.get("ytd")
        )
        return {
            "symbol": symbol,
            "latest_price": cls._decimal(row.get("price") or row.get("latestPrice")),
            "ytd_return": cls._normalize_return(ytd_raw),
            "pe_ratio": cls._decimal(row.get("pe") or row.get("peRatio") or row.get("priceEarningsRatio")),
            "market_cap": cls._decimal(row.get("marketCap") or row.get("mktCap")),
            "as_of_date": timezone.localdate(),
            "source": cls.name,
            "raw": row,
        }

    @staticmethod
    def _decimal(value):
        if value in (None, "", "None"):
            return None
        try:
            return Decimal(str(value))
        except (InvalidOperation, TypeError):
            return None

    @classmethod
    def _normalize_return(cls, value):
        parsed = cls._decimal(value)
        if parsed is None:
            return None
        if abs(parsed) > 1:
            return parsed / Decimal("100")
        return parsed


def get_market_data_provider():
    return FMPMarketDataProvider()
