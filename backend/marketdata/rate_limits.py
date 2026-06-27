PROVIDER_CAPABILITIES = {
    "fmp": {
        "index_constituents": True,
        "company_profile": True,
        "daily_prices": True,
        "latest_quote": True,
        "market_news": True,
        "stock_news": True,
        "metric_snapshot": True,
    },
    "alphavantage": {
        "index_constituents": False,
        "company_profile": True,
        "daily_prices": True,
        "latest_quote": True,
        "market_news": False,
        "stock_news": False,
        "metric_snapshot": False,
    },
    "csv": {
        "index_constituents": True,
        "company_profile": False,
        "daily_prices": False,
        "latest_quote": False,
        "market_news": False,
        "stock_news": False,
        "metric_snapshot": False,
    },
}


def provider_supports(provider_name, capability):
    return PROVIDER_CAPABILITIES.get(provider_name.lower(), {}).get(capability, False)
