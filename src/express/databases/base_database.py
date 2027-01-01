# Copyright (c) 2026 offish

from datetime import datetime
from typing import Any

from tf2_sku import is_metal
from tf2_utils import get_metal

from express import helpers
from express.exceptions import NoPriceError, SKUNotFoundError
from express.logger import get_logger
from express.types import SKU, DatabaseItemData, Intent, Stock, ValueDict
from express.utils import TIMEZONE

logger = get_logger()


class BaseDatabase:
    def __init__(self, username: str) -> None:
        self.username = username
        self.setup()

    def setup(self) -> None:
        raise NotImplementedError

    def _insert_or_replace_item(self, item: DatabaseItemData) -> None:
        raise NotImplementedError

    def _delete_item(self, sku: SKU) -> None:
        raise NotImplementedError

    def _delete_all_items(self) -> None:
        raise NotImplementedError

    def _get_items(self) -> list[DatabaseItemData]:
        raise NotImplementedError

    def _insert_trade(self, trade: dict) -> None:
        raise NotImplementedError

    def _get_trades_sorted(self) -> list[dict]:
        raise NotImplementedError

    @staticmethod
    def get_item_data_dict(sku: str, **kwargs: Any) -> DatabaseItemData:
        item_data = helpers.sku_to_item_data(sku)
        default_data = {
            "buy": None,
            "sell": None,
            "autoprice": True,
            "in_stock": 0,
            "max_stock": -1,
        }

        return item_data | default_data | kwargs

    def _add_mann_co_supply_crate_key(self) -> None:
        item_data = self.get_item_data_dict("5021;6")
        self.add_item(item_data)

    def has_price(self, sku: SKU) -> bool:
        data = self.get_item(sku)

        if data is None:
            return False

        return helpers.has_buy_and_sell_price(data)

    def find_item_by_name(self, normalized_name: str) -> DatabaseItemData | None:
        for item in self.get_items():
            if helpers.normalize_item_name(item["name"]) != normalized_name:
                continue

            if "_id" in item:
                del item["_id"]

            return item

        return None

    def get_normalized_item_name(self, sku: SKU) -> str | None:
        if item_name := self.get_item_name(sku):
            return helpers.normalize_item_name(item_name)

        return None

    def get_item_name(self, sku: SKU) -> str | None:
        item = self.get_item(sku) or {}
        return item.get("name")

    def get_trades(self, start_index: int, amount: int) -> dict[str, Any]:
        # sort newest trades first
        sorted_trades = self.get_trades_sorted()
        total_trades = len(sorted_trades)
        intended_end_index = start_index + amount
        trades = sorted_trades[start_index:intended_end_index]
        end_index = start_index + len(trades)

        return {
            "trades": trades,
            "total_trades": total_trades,
            "start_index": start_index,
            "end_index": end_index,
        }

    def get_price(self, sku: SKU, intent: Intent) -> tuple[int, int]:
        # metals does not exist in the database, but has value
        if is_metal(sku):
            return 0, get_metal(sku)

        item = self.get_item(sku) or {}

        # item does not exist in db or does not have a price
        if not item or not helpers.has_buy_and_sell_price(item):
            msg = f"No price found for {sku}"
            raise NoPriceError(msg)

        price = item[intent]
        keys = price.get("keys") or 0
        metal = price.get("metal") or 0

        return keys, metal

    def get_skus(self) -> list[SKU]:
        return helpers.get_skus(self.get_items())

    def get_autopriced(self) -> list[DatabaseItemData]:
        return [
            item
            for item in self.get_items()
            if item.get("autoprice", False) and item["sku"] != "-100;6"
        ]

    def get_item(self, sku: SKU) -> DatabaseItemData | None:
        for item in self.get_items():
            if item["sku"] != sku:
                continue

            if "_id" in item:
                del item["_id"]

            return item

        return None

    def get_stock(self, sku: SKU) -> Stock:
        data = self.get_item(sku)
        in_stock = data.get("in_stock", 0)
        max_stock = data.get("max_stock", -1)

        return Stock(in_stock=in_stock, max_stock=max_stock)

    def get_max_stock(self, sku: SKU) -> int:
        return self.get_stock(sku).max_stock

    def update_stock(self, stock: dict[SKU, int]) -> None:
        items = self.get_items()

        for item in items:
            sku = item["sku"]

            if sku not in stock:
                continue

            in_stock = stock[sku]

            # in_stock is the same, no need to update
            if in_stock == item.get("in_stock", 0):
                continue

            item["in_stock"] = in_stock
            self.update_item(item)

        logger.info("Updated stock for all items")

    def add_item(self, item: DatabaseItemData) -> None:
        sku = item["sku"]
        in_stock = item["in_stock"]
        max_stock = item["max_stock"]

        if is_metal(sku):
            logger.warning("Cannot add metal %s to database", sku)
            return

        if sku in self.get_skus():
            logger.warning("%s already exists in database", sku)
            return

        if in_stock < 0:
            logger.warning("%s cannot be less than zero", in_stock)
            return

        if max_stock == 0:
            logger.warning("%s cannot be zero", max_stock)
            return

        document = {
            "sku": sku,
            "name": item["name"],
            "buy": item["buy"] or {},
            "sell": item["sell"] or {},
            "autoprice": item["autoprice"],
            "in_stock": in_stock,
            "max_stock": max_stock,
            "color": item["color"],
            "image": item["image"],
        }

        self._insert_or_replace_item(document)
        logger.info("Added %s to database", sku)

    def update_item(self, item: DatabaseItemData) -> None:
        self._insert_or_replace_item(item)

    def update_price(self, sku: SKU, buy: ValueDict, sell: ValueDict, **kwargs: Any) -> None:
        data = self.get_item(sku)

        if not data:
            msg = f"{sku} does not exist in database!"
            raise SKUNotFoundError(msg)

        data["buy"] = buy
        data["sell"] = sell
        data["timestamp"] = datetime.now(TIMEZONE)
        data.update(kwargs)

        self._insert_or_replace_item(data)
        logger.info("Updated price for %s", sku)

    def get_items(self) -> list[DatabaseItemData]:
        return self._get_items().copy()

    def delete_item(self, sku: SKU) -> None:
        self._delete_item(sku)
        logger.info("Deleted %s from database", sku)

    def insert_trade(self, data: dict) -> None:
        self._insert_trade(data)
        logger.info("Offer was added to the database")
