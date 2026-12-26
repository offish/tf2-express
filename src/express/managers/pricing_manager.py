# Copyright (c) 2026 offish

import asyncio
from typing import Any

from aiohttp import ClientSession
from tf2_utils.utils import to_scrap

from express.exceptions import NoKeyPrice, WrongPriceFormat
from express.logger import get_logger
from express.managers.base_manager import BaseManager
from express.pricers.price_providers import get_price_provider
from express.utils import filter_skus, has_invalid_price_format

logger = get_logger()


class PricingManager(BaseManager):
    async def setup(self) -> None:
        self.autopriced_skus: list[str] = []
        self.autopriced_items: list[dict] = []
        self.session = ClientSession()

        self.provider = get_price_provider(
            self.options.general.price_provider,
            self.session,
            self.on_price_update,
        )

    @staticmethod
    def filter_items(item_list: list[dict]) -> dict:
        # must be autopriced items
        return {item["sku"]: item for item in item_list if item.get("autoprice", False)}

    async def on_price_update(self, data: dict) -> None:
        sku = data.get("sku")

        if not sku:
            msg = f"Price update has no SKU: {data}"
            raise WrongPriceFormat(msg)

        if sku not in self.autopriced_skus:
            return

        await self.update_price(sku, data, notify_listing_manager=True)

    def set_prices_updated(self) -> None:
        assert self.client.are_prices_updated is False
        self.client.are_prices_updated = True

    def get_item(self, sku: str) -> dict[str, Any]:
        return self.database.get_item(sku)

    def get_key_prices(self) -> dict:
        return self.database.get_item("5021;6")

    def get_key_scrap_price(self, intent: str) -> int:
        price = self.get_key_prices().get(intent)

        if "metal" not in price:
            msg = "Keys need to have a price in the database!"
            raise NoKeyPrice(msg)

        return to_scrap(price["metal"])

    def get_scrap_price(self, sku: str, intent: str) -> int:
        key_price = self.get_key_scrap_price(intent)
        keys, metal = self.database.get_price(sku, intent)
        return keys * key_price + to_scrap(metal)

    async def update_price(
        self,
        sku: str,
        data: dict,
        notify_listing_manager: bool,
    ) -> None:
        price = {"sku": sku} | data

        if has_invalid_price_format(price):
            msg = f"Price update has invalid format: {price}"
            raise WrongPriceFormat(msg)

        buy = price["buy"]
        sell = price["sell"]

        self.database.update_price(sku, buy, sell)

        if self.options.backpack_tf.enable and notify_listing_manager:
            await self.listing_manager.set_price_changed(sku)

    async def update_prices(
        self,
        prices: dict[str, dict],
        notify_listing_manager: bool = True,
    ) -> None:
        for sku, price in prices.items():
            await self.update_price(sku, price, notify_listing_manager)

        logger.info(f"Updated prices for {len(prices)} items")

    async def get_and_update_price(self, sku: str) -> None:
        price = await self.provider.get_price(sku)
        await self.update_price(sku, price, notify_listing_manager=True)

    async def get_and_update_prices(self, skus: list[str]) -> None:
        if len(skus) == 1:
            return await self.get_and_update_price(skus[0])

        prices = await self.provider.get_multiple_prices(skus)

        if not prices:
            logger.warning(f"No price data received for {skus} ({prices})")
            return None

        await self.update_prices(prices)
        return None

    async def update_pricelist(self) -> None:
        logger.info("Updating autopriced items...")

        autopriced_items = self.database.get_autopriced()
        skus = filter_skus(autopriced_items)

        if not skus:
            logger.info("No autopriced items to update")
            return

        prices = await self.provider.get_multiple_prices(skus)
        logger.debug(f"Got prices for {len(prices)} out of {len(skus)} items")
        # dont notify listing manager, we will create listings after this
        await self.update_prices(prices, notify_listing_manager=False)

        self.autopriced_items = autopriced_items
        self.autopriced_skus = skus

    def get_skus_changed(self) -> list[str]:
        current_autopriced = self.database.get_autopriced()
        changed_skus = set()

        old_pricelist = self.filter_items(self.autopriced_items)
        new_pricelist = self.filter_items(current_autopriced)

        for sku in new_pricelist:
            # item was added
            if sku not in old_pricelist:
                changed_skus.add(sku)
                continue

            buy_price = new_pricelist[sku]["buy"]
            sell_price = new_pricelist[sku]["sell"]

            # price have been changed and then reset with autoprice button
            if not buy_price or not sell_price:
                changed_skus.add(sku)

        return list(changed_skus)

    async def run(self) -> None:
        if self.options.backpack_tf.enable:
            await self.listing_manager.wait_until_ready()

        await self.update_pricelist()
        self.set_prices_updated()

        if self.options.backpack_tf.enable:
            await self.listing_manager.create_listings()

        # fetches prices and checks for pricelist changes
        while True:
            await asyncio.sleep(5)

            skus = self.get_skus_changed()

            # no changes to pricelist
            if not skus:
                continue

            logger.info("Pricelist has changed, updating prices and listings...")
            await self.get_and_update_prices(skus)

            autopriced_items = self.database.get_autopriced()
            self.autopriced_items = autopriced_items
            self.autopriced_skus = filter_skus(autopriced_items)

    async def close(self) -> None:
        await self.provider.close()
        await self.session.close()
