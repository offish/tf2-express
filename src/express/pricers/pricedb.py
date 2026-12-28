# Copyright (c) 2026 offish

from collections.abc import Callable, Coroutine
from typing import Any

from aiohttp import ClientSession
from socketio import AsyncClient
from socketio.exceptions import ConnectionError  # noqa: A004

from express import helpers
from express.logger import get_logger
from express.pricers.base_pricer import BasePricer
from express.types import SKU, PriceDictWithSKU

logger = get_logger()


class BasePriceDB:
    def __init__(self, session: ClientSession) -> None:
        self.session = session
        self.api_url = "https://pricedb.io/api"

    async def request(self, method: str, endpoint: str, **kwargs: Any) -> dict:
        url = f"{self.api_url}/{endpoint}"

        logger.debug("requesting %s %s with %s", method, url, kwargs)

        async with self.session.request(method.upper(), url, **kwargs) as resp:
            resp.raise_for_status()
            data = await resp.json()
            logger.debug("got data for %s %s", url, str(data)[:50])

        return data

    async def get_price(self, sku: SKU) -> PriceDictWithSKU:
        return await self.request("GET", f"item/{sku}")

    async def get_schema(self) -> list[PriceDictWithSKU]:
        items = await self.request("GET", "autob/items")
        return items.get("items", [])

    async def get_items_bulk(self, skus: list[SKU]) -> list[PriceDictWithSKU]:
        skus = helpers.get_unique_skus(skus)
        return await self.request("POST", "items-bulk", json={"skus": skus})

    async def get_prices_by_schema(self, skus: list[SKU]) -> list[PriceDictWithSKU]:
        schema = await self.get_schema()
        return [item for item in schema if item["sku"] in skus]

    async def get_multiple_prices(self, skus: list[SKU]) -> dict[SKU, PriceDictWithSKU]:
        skus = helpers.get_unique_skus(skus)
        data = []

        if len(skus) <= 50:
            data = await self.get_items_bulk(skus)
        else:
            data = await self.get_prices_by_schema(skus)

        return {price["sku"]: price for price in data}


class PriceDB(BasePriceDB, BasePricer):
    def __init__(
        self,
        session: ClientSession,
        callback: Callable[[dict], Coroutine[Any, Any, None]],
    ) -> None:
        super().__init__(session)
        BasePricer.__init__(self, session, callback)

        self.sio = AsyncClient()
        self.sio.on("connect", self.on_connect)
        self.sio.on("disconnect", self.on_disconnect)
        self.sio.on("price", self.on_price_update)
        self.sio.on("connect_error", self.on_connect_error)

    async def on_connect(self) -> None:
        logger.info("Connected to PriceDB socket")

    async def on_disconnect(self) -> None:
        logger.warning("Disconnected from PriceDB socket")

    async def on_connect_error(self, data: dict) -> None:
        logger.warning("Connection error: %s", data)

    async def on_price_update(self, data: dict) -> None:
        if data.get("success") is not True:
            return

        await self.callback(data)

    async def listen(self) -> None:
        logger.info("Connecting to PriceDB socket...")

        while True:
            try:
                await self.sio.connect("ws://ws.pricedb.io/")
                break
            except ConnectionError:
                logger.warning("Failed to connect to PriceDB socket - retrying in 5s")
                await self.sio.sleep(5)
                continue

        await self.sio.wait()

    async def close(self) -> None:
        await self.sio.disconnect()
