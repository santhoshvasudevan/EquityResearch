from time import monotonic

import requests
from django.conf import settings
from django.utils.dateparse import parse_datetime
from django.utils.timezone import make_aware

from marketdata.exceptions import ProviderQuotaExceededError, ProviderRateLimitError, ProviderUnavailableError
from marketdata.models import ProviderApiCall

from .base import NewsProvider


class FMPNewsProvider(NewsProvider):
    name = "fmp"

    def __init__(self, api_key=None, base_url=None, timeout=30):
        self.api_key = api_key or settings.FMP_API_KEY
        self.base_url = (base_url or settings.FMP_BASE_URL).rstrip("/")
        self.timeout = timeout

    def _get(self, path, params=None):
        started = monotonic()
        if not self.api_key or self.api_key == "replace-with-your-fmp-api-key":
            raise ProviderUnavailableError("FMP_API_KEY is required for live data refreshes.")
        merged = {**(params or {}), "apikey": self.api_key}
        response = None
        error = None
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
            self._log_call(path, params or {}, response.status_code, True, "", "", started)
            return data
        except requests.RequestException as exc:
            error = ProviderUnavailableError(f"FMP news network error for {path}: {exc}")
            self._log_call(path, params or {}, getattr(response, "status_code", None), False, type(error).__name__, str(error), started)
            raise error from exc
        except ValueError as exc:
            error = ProviderUnavailableError(f"FMP news returned malformed JSON for {path}.")
            self._log_call(path, params or {}, getattr(response, "status_code", None), False, type(error).__name__, str(error), started)
            raise error from exc
        except Exception:
            if error is not None:
                self._log_call(path, params or {}, getattr(response, "status_code", None), False, type(error).__name__, str(error), started)
            raise

    @staticmethod
    def _error_message(response):
        try:
            return response.json().get("Error Message", "")
        except ValueError:
            return response.text[:300]

    def _log_call(self, endpoint_name, params, status_code, success, error_type, error_message, started):
        if not getattr(settings, "ENABLE_API_CALL_LOGGING", True):
            return
        ProviderApiCall.objects.create(
            provider=self.name,
            endpoint_name=endpoint_name,
            symbol=(params.get("symbols") or "") if isinstance(params, dict) else "",
            status_code=status_code,
            success=success,
            error_type=error_type or "",
            error_message=(error_message or "")[:1000],
            duration_ms=int((monotonic() - started) * 1000),
        )

    def get_market_news(self, market="US", limit=100):
        rows = self._get("/news/stock-latest", {"limit": limit})
        return [self.parse_article(row) for row in rows]

    def get_stock_news(self, symbol, limit=100):
        rows = self._get("/news/stock", {"symbols": symbol, "limit": limit})
        return [self.parse_article(row) for row in rows]

    @staticmethod
    def parse_article(row):
        published = parse_datetime(row.get("publishedDate") or row.get("date") or "")
        if published and published.tzinfo is None:
            published = make_aware(published)
        return {
            "title": row.get("title") or "",
            "url": row.get("url") or "",
            "source_name": row.get("site") or row.get("publisher") or row.get("source") or "FMP",
            "published_at": published,
            "summary": row.get("text") or row.get("summary") or "",
            "raw_content": row.get("text") or "",
            "tickers": [t.strip().upper() for t in (row.get("symbol") or row.get("tickers") or "").replace(",", " ").split() if t.strip()],
            "sentiment_label": (row.get("sentiment") or "UNKNOWN").upper(),
            "sentiment_score": row.get("sentimentScore"),
            "provider_article_id": row.get("id") or "",
        }


def get_news_provider():
    return FMPNewsProvider()
