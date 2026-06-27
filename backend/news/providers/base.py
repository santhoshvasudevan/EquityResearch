from abc import ABC, abstractmethod


class BaseNewsProvider(ABC):
    name = "base"

    @abstractmethod
    def get_market_news(self, market="US", limit=50):
        raise NotImplementedError

    @abstractmethod
    def get_stock_news(self, symbol, limit=20):
        raise NotImplementedError


NewsProvider = BaseNewsProvider
