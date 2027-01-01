# Copyright (c) 2026-2027 offish

import asyncio
from collections.abc import Sequence

from aiohttp import ClientSession
from tf2_sku import is_key, is_metal
from tf2_utils import Item, get_metal, get_sku

from express import helpers
from express.exceptions import NoPriceError, PriceFormatError
from express.logger import get_logger
from express.managers.base_manager import BaseManager
from express.pricers import get_price_provider
from express.types import SKU, DatabaseItemData, Intent, ItemData

logger = get_logger()


class PricingManager(BaseManager):
    async def setup(self) -> None:
        self._autopriced_skus: list[str] = []
        self._autopriced_items: list[dict] = []
        self._session = ClientSession()

        self.provider = get_price_provider(
            self.options.general.price_provider,
            self._session,
            self._on_price_update,
        )

    def get_key_prices(self) -> DatabaseItemData:
        return self.database.get_item("5021;6")

    def get_key_price(self, intent: Intent) -> int:
        price = self.get_key_prices().get(intent)

        if "metal" not in price:
            msg = "Mann Co. Supply Crate Key must have a price in the database!"
            raise NoPriceError(msg)

        return price["metal"]

    def get_price(self, sku: SKU, intent: Intent) -> int:
        key_price = self.get_key_price(intent)
        keys, metal = self.database.get_price(sku, intent)
        return keys * key_price + metal

    async def update_price(self, sku: SKU, data: dict, update_listing: bool) -> None:
        price = {"sku": sku} | data

        if helpers.has_invalid_price_format(price):
            msg = f"Price update has invalid format: {price}"
            raise PriceFormatError(msg)

        buy = price["buy"]
        sell = price["sell"]

        self.database.update_price(sku, buy, sell)

        if self.options.backpack_tf.enable and update_listing:
            await self.listing_manager.set_price_changed(sku)

    def get_items_value(self, intent: Intent, items: Sequence[ItemData]) -> int:
        key_price = self.get_key_price(intent)
        skus = self.database.get_skus()
        metal = 0

        for item_data in items:
            item = Item(item_data)

            if not item.is_tf2():
                if intent == "sell":
                    return -1

                # we dont add any price for that item -> skip
                continue

            price = self._valuate_item(item, intent, key_price, skus)

            # unpriced -> stop as we cant know the total price
            if price == 0 and intent == "sell":
                return -1

            metal += price

        return metal

    def _is_craft_hat(self, item: Item | ItemData) -> bool:
        if not self.options.offers.enable_craft_hats:
            return False

        if isinstance(item, dict):
            item = Item(item)

        return item.is_craft_hat()

    def _valuate_item(self, item: Item, intent: Intent, key_price: int, skus: list[SKU]) -> int:
        sku = get_sku(item)
        keys, metal = 0, 0

        if is_key(sku):
            keys = 1

        elif is_metal(sku):
            metal = get_metal(sku)

        elif sku in skus:
            keys, metal = self.database.get_price(sku, intent)

        elif self._is_craft_hat(item):
            keys, metal = self.database.get_price("-100;6", intent)

        value = keys * key_price + metal
        logger.debug("%s for %s has value %s", intent, sku, value)

        return value

    @staticmethod
    def _filter_items(item_list: list[dict]) -> dict:
        # must be autopriced items
        return {item["sku"]: item for item in item_list if item.get("autoprice", False)}

    async def _on_price_update(self, data: dict) -> None:
        sku = data.get("sku")

        if not sku:
            msg = f"Price update has no SKU: {data}"
            raise PriceFormatError(msg)

        if sku not in self._autopriced_items:
            return

        await self.update_price(sku, data, update_listing=True)

    async def _update_prices(self, prices: dict[SKU, dict], update_listing: bool = True) -> None:
        for sku, price in prices.items():
            await self.update_price(sku, price, update_listing)

        logger.info("Updated prices for %s items", len(prices))

    async def _get_and_update_price(self, sku: SKU) -> None:
        price = await self.provider.get_price(sku)
        await self.update_price(sku, price, update_listing=True)

    async def _get_and_update_prices(self, skus: list[SKU]) -> None:
        if len(skus) == 1:
            return await self._get_and_update_price(skus[0])

        prices = await self.provider.get_multiple_prices(skus)

        if not prices:
            logger.warning("No price data received for %s (%s)", skus, prices)
            return None

        await self._update_prices(prices)
        return None

    async def _update_pricelist(self) -> None:
        logger.info("Updating autopriced items...")

        autopriced_items = self.database.get_autopriced()
        skus = helpers.get_skus(autopriced_items)

        if not skus:
            logger.info("No autopriced items to update")
            return

        prices = await self.provider.get_multiple_prices(skus)
        logger.debug("Got prices for %s out of %s items", len(prices), len(skus))
        # dont notify listing manager, we will create listings after this
        await self._update_prices(prices, update_listing=False)

        self._autopriced_items = autopriced_items
        self.autopriced_skus = skus

    def _get_skus_changed(self) -> list[SKU]:
        current_autopriced = self.database.get_autopriced()
        changed_skus = set()

        old_pricelist = self._filter_items(self.autopriced_items)
        new_pricelist = self._filter_items(current_autopriced)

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

        await self._update_pricelist()
        self.client.event_prices_set.set()

        if self.options.backpack_tf.enable:
            await self.listing_manager.create_listings()

        # fetches prices and checks for pricelist changes
        while True:
            await asyncio.sleep(5)

            skus = self._get_skus_changed()

            # no changes to pricelist
            if not skus:
                continue

            logger.info("Pricelist has changed, updating prices and listings...")
            await self._get_and_update_prices(skus)

            autopriced_items = self.database.get_autopriced()
            self._autopriced_items = autopriced_items
            self._autopriced_skus = helpers.get_skus(autopriced_items)

    async def close(self) -> None:
        await self.provider.close()
        await self._session.close()
