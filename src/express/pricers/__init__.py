# Copyright (c) 2026 offish

from collections.abc import Callable

from aiohttp import ClientSession

from express.pricers.base_pricer import BasePricer
from express.pricers.pricedb import PriceDB

PROVIDERS: list[BasePricer] = [PriceDB]


def get_price_provider(
    provider: str,
    session: ClientSession,
    callback: Callable[[dict], None],
) -> BasePricer:
    for i in PROVIDERS:
        if provider.lower() == i.__name__.lower():
            return i(session, callback)

    msg = f"Unknown provider: {provider}"
    raise ValueError(msg)


__all__ = ["PROVIDERS", "BasePricer", "PriceDB", "get_price_provider"]
