from django.conf import settings

from marketdata.exceptions import ProviderUnsupportedCapabilityError
from marketdata.rate_limits import provider_supports

from .fmp_provider import FMPNewsProvider


def get_news_provider(name):
    normalized = (name or "").lower()
    if normalized == "fmp":
        return FMPNewsProvider()
    raise ProviderUnsupportedCapabilityError(f"Unknown news provider: {name}")


def news_provider_names_for(capability, requested="auto"):
    if requested and requested != "auto":
        if not provider_supports(requested, capability):
            raise ProviderUnsupportedCapabilityError(f"{requested} does not support {capability}.")
        return [requested]
    names = [settings.NEWS_PRIMARY_PROVIDER]
    if settings.ENABLE_PROVIDER_FALLBACK:
        names.extend(settings.NEWS_FALLBACK_PROVIDERS)
    return [name for name in dict.fromkeys(names) if provider_supports(name, capability)]
