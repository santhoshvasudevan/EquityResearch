from django.conf import settings

from marketdata.exceptions import ProviderUnsupportedCapabilityError
from marketdata.rate_limits import provider_supports

from .alphavantage_provider import AlphaVantageProvider
from .csv_provider import CSVMarketDataProvider
from .fmp_provider import FMPMarketDataProvider


def get_provider(name, **kwargs):
    normalized = (name or "").lower()
    if normalized == "fmp":
        return FMPMarketDataProvider()
    if normalized == "alphavantage":
        return AlphaVantageProvider()
    if normalized == "csv":
        return CSVMarketDataProvider(csv_path=kwargs.get("csv_path"))
    raise ProviderUnsupportedCapabilityError(f"Unknown market data provider: {name}")


def provider_names_for(capability, requested="auto"):
    if requested and requested != "auto":
        if not provider_supports(requested, capability):
            raise ProviderUnsupportedCapabilityError(f"{requested} does not support {capability}.")
        return [requested]
    names = [settings.MARKETDATA_PRIMARY_PROVIDER]
    if settings.ENABLE_PROVIDER_FALLBACK:
        names.extend(settings.MARKETDATA_FALLBACK_PROVIDERS)
    return [name for name in dict.fromkeys(names) if provider_supports(name, capability)]
