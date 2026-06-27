class ProviderError(RuntimeError):
    pass


class ProviderRateLimitError(ProviderError):
    pass


class ProviderQuotaExceededError(ProviderError):
    pass


class ProviderUnavailableError(ProviderError):
    pass


class ProviderUnsupportedCapabilityError(ProviderError):
    pass


class ProviderBadResponseError(ProviderError):
    pass
