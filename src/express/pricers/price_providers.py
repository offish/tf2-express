# Copyright (c) 2026 offish

from collections.abc import Callable

from aiohttp import ClientSession

from .price_provider import PriceProvider
from .pricedb import PriceDB

PROVIDERS: list[PriceProvider] = [PriceDB]


def get_price_provider(
    provider: str,
    session: ClientSession,
    callback: Callable[[dict], None],
) -> PriceProvider:
    for i in PROVIDERS:
        if provider.lower() == i.__name__.lower():
            return i(session, callback)

    msg = f"Unknown provider: {provider}"
    raise ValueError(msg)
