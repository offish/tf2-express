# Copyright (c) 2026 offish

from collections.abc import Callable, Coroutine
from typing import Any

from aiohttp import ClientSession

from express.types import SKU, PriceDict, PriceDictWithSKU


class BasePricer:
    def __init__(
        self,
        session: ClientSession,
        callback: Callable[[dict], Coroutine[Any, Any, None]],
    ) -> None:
        """Callback has to get a dict with the following format:

        .. code-block:: json
            {
                "sku": "5021;6",
                "buy": {
                    "keys": 0,
                    "metal": 60.44,
                },
                "sell": {
                    "keys": 0,
                    "metal": 60.55,
                }
            }
        """
        self.session = session
        self.callback = callback

    async def get_price(self, sku: SKU) -> PriceDictWithSKU:
        """Has to return a dict with the following format:

        .. code-block:: json
            {
                "sku": "5021;6",
                "buy": {
                    "keys": 0,
                    "metal": 60.44,
                },
                "sell": {
                    "keys": 0,
                    "metal": 60.55,
                }
            }
        """
        raise NotImplementedError

    async def get_multiple_prices(self, skus: list[SKU]) -> dict[SKU, PriceDict]:
        """Has to return a list of dicts with the following format:

        .. code-block:: json

            {
                "5021;6": {
                    "buy": {
                        "keys": 0,
                        "metal": 60.44,
                    },
                    "sell": {
                        "keys": 0,
                        "metal": 60.55,
                    }
                },
                "263;6": {
                    "buy": {
                        "keys": 0,
                        "metal": 1.44,
                    },
                    "sell": {
                        "keys": 0,
                        "metal": 1.55,
                    }
                }
            }

        """
        raise NotImplementedError

    async def listen(self) -> None:
        raise NotImplementedError

    async def close(self) -> None:
        raise NotImplementedError
