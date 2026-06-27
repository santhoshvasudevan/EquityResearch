from abc import ABC, abstractmethod


class BaseMarketDataProvider(ABC):
    name = "base"

    @abstractmethod
    def get_index_constituents(self, index_symbol: str):
        raise NotImplementedError

    @abstractmethod
    def get_company_profile(self, symbol: str):
        raise NotImplementedError

    @abstractmethod
    def get_daily_prices(self, symbol: str, start_date, end_date):
        raise NotImplementedError

    @abstractmethod
    def get_latest_quote(self, symbol: str):
        raise NotImplementedError

    def get_stock_metric_snapshot(self, symbol: str):
        raise NotImplementedError

    def get_stock_metric_snapshots(self, symbols: list[str]):
        return [self.get_stock_metric_snapshot(symbol) for symbol in symbols]

    def get_sp500_constituents(self):
        return self.get_index_constituents("SP500")

    def get_historical_prices(self, symbol, from_date=None, to_date=None):
        return self.get_daily_prices(symbol, from_date, to_date)


MarketDataProvider = BaseMarketDataProvider
