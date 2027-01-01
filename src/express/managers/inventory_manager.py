# Copyright (c) 2026-2027 offish

import asyncio
from typing import Any

from aiohttp import ClientResponseError, ClientSession, ContentTypeError
from tf2_utils import InvalidInventory, map_inventory
from tf2_utils.providers.providers import PROVIDERS, SteamCommunity

from express import helpers
from express.logger import get_logger
from express.managers.base_manager import BaseManager
from express.types import SKU, ItemData

logger = get_logger()


class InventoryManager(BaseManager):
    async def setup(self) -> None:
        inventory_provider = self.options.inventory.provider
        api_key = self.options.inventory.api_key

        self._our_inventory: list[dict] = []
        self._their_inventory: list[dict] = []
        self._session = ClientSession()

        # default to steamcommunity
        self.provider = SteamCommunity()

        # default to steam if no api_key is given
        if not api_key:
            return

        provider_name = inventory_provider.lower()

        # loop through providers create object
        for i in PROVIDERS:
            if provider_name == i.__name__.lower():
                # set the first found provider and then stop
                self.provider = i(api_key)
                return

    def set_inventory_changed(self) -> None:
        # notify listing manager inventory has changed (stock needs to be updated)
        if self.options.backpack_tf.enable:
            self.client.listing_manager.set_inventory_changed()

    async def fetch(self, steam_id: str) -> dict[str, Any]:
        url, params = self.provider.get_url_and_params(steam_id, 440, 2)
        headers = self.provider.headers or None

        try:
            async with self._session.get(url, params=params, headers=headers) as resp:
                resp.raise_for_status()
                return await resp.json()
        except (ClientResponseError, ContentTypeError) as e:
            return {"success": False, "error": str(e)}

    async def fetch_inventory(self, steam_id: str) -> list[ItemData] | None:
        for i in range(5):
            try:
                inventory = await self.fetch(steam_id)
                return map_inventory(inventory, add_skus=True, skip_untradable=True)
            except InvalidInventory:
                logger.debug("Failed to fetch inventory for %s. Retrying...", steam_id)
                await asyncio.sleep(2**i)

        logger.warning("Failed to fetch inventory for %s", steam_id)
        return None

    async def fetch_our_inventory(self) -> list[ItemData]:
        inventory = await self.fetch_inventory(self.client.steam_id)
        assert inventory is not None, "Inventory could not be loaded"
        self._our_inventory = inventory
        logger.info("Fetched our inventory")
        return self._our_inventory

    def get_our_inventory(self) -> list[ItemData]:
        return self._our_inventory.copy()

    async def fetch_their_inventory(self, steam_id: str) -> list[ItemData]:
        return await self.fetch_inventory(steam_id)

    def get_in_stock(self, sku: SKU) -> int:
        stock = self.get_stock()
        return stock.get(sku, 0)

    def get_keys_scrap_in_inventory(self) -> tuple[int, int]:
        inventory = self._our_inventory
        keys = helpers.get_keys_in_inventory(inventory)
        metal = helpers.get_metal_value(inventory)
        return keys, metal

    def get_last_item_in_our_inventory(self, sku: SKU) -> ItemData | None:
        inventory = self.get_our_inventory()
        inventory.reverse()

        for item in inventory:
            if item["sku"] == sku:
                return item

        return None

    async def close(self) -> None:
        await self._session.close()
