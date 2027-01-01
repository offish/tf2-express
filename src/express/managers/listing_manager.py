# Copyright (c) 2026 offish

import asyncio
from dataclasses import asdict

from aiohttp import ClientSession
from backpack_tf import AsyncBackpackTF, Listing
from tf2_utils import (
    get_metal,
    get_sku,
    is_key,
    is_metal,
    is_pure,
    to_scrap,
)

from express.exceptions import InvalidListingError
from express.listing import (
    ListingConstruct,
    get_listing_key,
    get_matching_listing,
    has_enough_stock,
    surpasses_max_stock,
)
from express.logger import get_logger
from express.managers.base_manager import BaseManager
from express.utils import has_buy_and_sell_price, has_correct_price_format

logger = get_logger()


class ListingManager(BaseManager):
    async def setup(self) -> None:
        self.can_list = False
        self._listings = {}
        self._has_updated_listings = True
        self._is_ready = False

        self.session = ClientSession()
        self.backpack_tf = AsyncBackpackTF(
            self.session,
            token=self.options.backpack_tf.access_token,
            steam_id=self.client.steam_id,
            api_key=self.options.backpack_tf.api_key,
            user_agent=self.options.backpack_tf.user_agent,
        )

    async def wait_until_ready(self) -> None:
        while not self._is_ready:
            await asyncio.sleep(0.1)

    async def set_user_agent(self) -> bool:
        user_agent = await self.backpack_tf.register_user_agent()
        logger.debug(f"User agent: {user_agent}")
        return user_agent.get("status") == "active"

    def set_inventory_changed(self) -> None:
        logger.debug("Inventory changed")
        self._has_updated_listings = False

    async def set_price_changed(self, sku: str) -> None:
        logger.debug(f"Updating listing for {sku}...")

        for intent in ["buy", "sell"]:
            if self.is_listed(sku, intent):
                await self.delete_listing(sku, intent)

            await self.create_listing(sku, intent)

    def set_listing(self, listing: Listing, construct: ListingConstruct) -> None:
        listing_key = get_listing_key(construct.intent, construct.sku)
        listing_data = asdict(listing) | construct.listing | construct.listings_variables

        if construct.asset_id > 0:
            listing_data["asset_id"] = construct.asset_id

        logger.debug(f"Setting listing {listing_key=} {listing_data=}")
        self._listings[listing_key] = listing_data

        intent = construct.intent.capitalize()
        logger.info(f"{intent} listing was created for {construct.sku}")

    async def is_backpack_tf_banned(self, steam_id: str | int) -> bool:
        if not self.options.backpack_tf.check_bans:
            return False

        return await self.backpack_tf.is_banned(steam_id)

    def _get_listing_variables(self, sku: str, currencies: dict) -> dict:
        formatted_identifier = sku.replace(";", "_")

        if self.options.backpack_tf.use_item_name:
            formatted_identifier = self.database.get_normalized_item_name(sku)

        keys = currencies["keys"]
        metal = currencies["metal"]
        max_stock = self.database.get_max_stock(sku)
        in_stock = self.inventory_manager.get_in_stock(sku)
        max_stock_string = str(max_stock)

        if max_stock == -1:
            max_stock_string = "∞"

        price = f"{metal} ref"

        if keys > 0:
            price = f"{keys} keys {metal} ref"

        variables = {
            "sku": sku,
            "in_stock": in_stock,
            "max_stock": max_stock,
            "formatted_identifier": formatted_identifier,
            "price": price,
            "max_stock_string": max_stock_string,
        }

        logger.debug(f"Listing variables: {variables}")
        return variables

    def get_listing_details(self, sku: str, intent: str, currencies: dict) -> str:
        variables = self._get_listing_variables(sku, currencies)

        return (
            self.options.messages.buy_listing_details.format(**variables)
            if intent == "buy"
            else self.options.messages.sell_listing_details.format(**variables)
        )

    def _get_asset_id_for_sku(self, sku: str) -> int:
        asset_id = self.inventory_manager.get_last_item_in_our_inventory(sku)["assetid"]
        return int(asset_id)

    def _is_asset_id_in_inventory(self, asset_id: str | int) -> bool:
        if isinstance(asset_id, int):
            asset_id = str(asset_id)

        return any(
            item["assetid"] == asset_id for item in self.inventory_manager.get_our_inventory()
        )

    async def _update_listing(self, listing: dict) -> None:
        logger.debug(f"Updating listing {listing=}")

        sku = listing["sku"]
        intent = listing["intent"]
        stock = self.inventory_manager.get_stock()
        in_stock = stock.get(sku, 0)
        max_stock = listing["max_stock"]

        # nothing to update
        if in_stock == listing["in_stock"]:
            return None

        keys = int(listing.get("keys", 0))
        metal = float(listing.get("metal", 0.0))

        # not enough pure anymore
        if intent == "buy" and not self.has_enough_pure(keys, metal):
            return await self.delete_listing(sku, intent)

        # we dont have the item anymore
        if not has_enough_stock(intent, in_stock):
            return await self.delete_listing(sku, intent)

        # remove listing if max stock has been reached
        if surpasses_max_stock(intent, in_stock, max_stock):
            return await self.delete_listing(sku, intent)

        asset_id = listing.get("asset_id", 0)

        if intent == "sell" and not self._is_asset_id_in_inventory(asset_id):
            await self.delete_listing(sku, intent)
            await self.create_listing(sku, intent)
            return None

        # stock was most likely changed
        await self.create_listing(sku, intent)
        return None

    def is_listed(self, sku: str, intent: str) -> bool:
        key = get_listing_key(intent, sku)
        return key in self._listings

    def has_enough_pure(self, keys: int, metal: float) -> bool:
        inventory = self.inventory_manager.get_our_inventory()
        keys_amount = 0
        scrap_amount = 0

        for i in inventory:
            sku = get_sku(i)

            if is_key(sku):
                keys_amount += 1
                continue

            if is_pure(sku):
                scrap_amount += get_metal(sku)
                continue

        key_scrap_price = self.client.pricing_manager.get_key_scrap_price("buy")
        scrap_total = keys_amount * key_scrap_price + scrap_amount
        return scrap_total >= keys * key_scrap_price + to_scrap(metal)

    def get_priced_skus(self) -> list[str]:
        pricelist = self.database.get_items()
        return [item["sku"] for item in pricelist if has_buy_and_sell_price(item)]

    def create_listing_construct(
        self,
        sku: str,
        intent: str,
    ) -> ListingConstruct | None:
        logger.debug(f"Creating construct for listing {intent=} {sku=}")

        # listing random craft hats and weps not supported
        if sku in ["-50;6", "-100;6"]:
            return None

        if self.is_listed(sku, intent):
            logger.debug(f"{intent} listing for {sku} already exists")
            return None

        item = self.database.get_item(sku)
        assert has_correct_price_format(item), f"Item has wrong price format: {item}"

        currencies = item[intent]
        keys = int(currencies.get("keys", 0))
        metal = float(currencies.get("metal", 0.0))
        currencies = {
            "keys": keys,
            "metal": metal,
        }

        listing_variables = self._get_listing_variables(sku, currencies)
        in_stock = listing_variables["in_stock"]
        max_stock = listing_variables["max_stock"]

        if not has_enough_stock(intent, in_stock):
            logger.debug(f"Not enough stock for {sku} to create a sell listing")
            return None

        if surpasses_max_stock(intent, in_stock, max_stock):
            logger.debug(f"Max stock reached for {sku} to create a buy listing")
            return None

        if intent == "buy" and not self.has_enough_pure(keys, metal):
            logger.debug(f"Not enough pure for {sku} to create a buy listing")
            return None

        asset_id = 0

        if intent == "sell":
            asset_id = self._get_asset_id_for_sku(sku)
            logger.debug(f"Asset ID for {sku} is {asset_id}")

        details = self.get_listing_details(sku, intent, currencies)
        logger.debug(f"creating listing {sku=} {intent=} {currencies=} {asset_id=}")
        logger.debug(f"{details=}")

        return ListingConstruct(
            sku,
            intent,
            currencies,
            details,
            asset_id,
            listing_variables,
        )

    def create_sell_constructs(self) -> list[ListingConstruct]:
        logger.debug("Collecting data for sell listings...")

        listings = []
        skus = self.get_priced_skus()

        # first list the items we have in our inventory
        for item in self.inventory_manager.get_our_inventory():
            sku = get_sku(item)

            # we dont care about metal
            if is_metal(sku):
                continue

            # item has to be priced
            if sku not in skus:
                logger.debug(f"{sku} does not have both buy and sell price")
                continue

            data = self.create_listing_construct(sku, "sell")

            if data is None:
                continue

            listings.append(data)

        return listings

    def create_buy_constructs(self) -> list[ListingConstruct]:
        logger.debug("Collecting data for buy listings...")

        skus = self.get_priced_skus()
        listings = []

        for sku in skus:
            data = self.create_listing_construct(sku, "buy")

            if data is None:
                continue

            listings.append(data)

        return listings

    async def create_listing(self, sku: str, intent: str) -> bool:
        data = self.create_listing_construct(sku, intent)

        if data is None:
            return False

        listing = await self.backpack_tf.create_listing(**data.listing)
        logger.debug(f"{asdict(listing)}")

        if listing.id:
            self.set_listing(listing, data)

            logger.info(f"{intent.capitalize()} listing was created for {sku}")
            return True

        return False

    async def create_listings(self) -> None:
        logger.info("Creating listings...")

        created_listings = 0
        listings = self.create_sell_constructs() + self.create_buy_constructs()

        listings_created = await self.backpack_tf.create_listings(
            [i.listing for i in listings],
        )
        logger.debug(f"{[asdict(i) for i in listings_created]}")

        for construct in listings:
            sku = construct.sku
            intent = construct.intent
            listing = get_matching_listing(construct, listings_created)

            # probably not enough pure, so listing is not active
            if listing is None:
                logger.debug(f"No matching listing found for {intent} {sku}")
                continue

            self.set_listing(listing, construct)
            created_listings += 1

        if not created_listings:
            logger.warning("No listings were created")
        else:
            logger.info(f"Created {created_listings} listings")

        logger.info("Done with creating listings")

    async def delete_listing(self, sku: str, intent: str) -> None:
        logger.debug(f"Removing {intent} listing for {sku}")

        if not self.is_listed(sku, intent):
            msg = f"No existing listing for {sku}"
            raise InvalidListingError(msg)

        key = get_listing_key(intent, sku)
        listing = self._listings[key]
        asset_id = listing.get("asset_id", 0)
        item_name = listing["item"].get("baseName")
        assert item_name is not None, "Item name is None"

        if asset_id:
            success = await self.backpack_tf.delete_listing_by_asset_id(asset_id)
        else:
            success = await self.backpack_tf.delete_listing_by_item_name(item_name)

        if success is not True:
            logger.error(f"Error when trying to delete {intent} listing for {sku}")
            logger.error(success)
            return

        del self._listings[key]
        logger.info(f"Deleted {intent} listing for {sku}")

    async def run(self) -> None:
        if not await self.set_user_agent():
            logger.error("Error when trying to register Backpack.TF user agent")
            return

        logger.info("Backpack.TF user agent is now active")
        await self.backpack_tf.delete_all_listings()
        self._is_ready = True
        logger.info("Deleted all listings")

        while True:
            if self._has_updated_listings or not self._listings:
                await asyncio.sleep(1)
                continue

            logger.info("Updating our listings...")

            for i in self._listings:
                listing = self._listings[i]
                await self._update_listing(listing)

            logger.info("All listings were updated!")

            self._has_updated_listings = True

    async def close(self) -> None:
        await self.session.close()
        await self.backpack_tf.delete_all_listings()
        logger.info("Deleted all listings")
        self._listings.clear()
        await self.backpack_tf.stop_user_agent()
        logger.info("Stopped Backpack.TF user agent")
