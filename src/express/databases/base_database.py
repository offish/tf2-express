# Copyright (c) 2026 offish

from datetime import datetime
from typing import Any

from tf2_sku import is_metal
from tf2_utils import normalize_item_name

from express import helpers
from express.logger import get_logger
from express.types import SKU, DatabaseItemData, Stock
from express.utils import TIMEZONE

logger = get_logger()


class BaseDatabase:
    def __init__(self, username: str) -> None:
        raise NotImplementedError

    def _add_key_for_first_time(self) -> None:
        self.add_item(**helpers.sku_to_item_data("5021;6"))

    def has_price(self, sku: SKU) -> bool:
        data = self.get_item(sku)

        if not data:
            return False

        return helpers.has_buy_and_sell_price(data)

    def find_item_by_name(self, normalized_name: str) -> DatabaseItemData | None:
        for item in self.get_items():
            if normalize_item_name(item["name"]) != normalized_name:
                continue

            if "_id" in item:
                del item["_id"]

            return item

        return None

    def get_normalized_item_name(self, sku: SKU) -> str | None:
        item = self.get_item(sku)

        if item:
            return normalize_item_name(item["name"])

        return None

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

    def get_price(self, sku: SKU, intent: str) -> tuple[int, float]:
        # metals does not exist in the database, but has value
        if sku == "5002;6":
            return 0, 1.0

        if sku == "5001;6":
            return 0, 0.33

        if sku == "5000;6":
            return 0, 0.11

        item_price = self.get_item(sku)

        # item does not exist in db or does not have a price
        if not item_price or not helpers.has_buy_and_sell_price(item_price):
            return 0, 0.0

        price = item_price[intent]
        keys = price.get("keys", 0)
        metal = price.get("metal", 0.0)

        return keys, metal

    def get_skus(self) -> list[SKU]:
        return [item["sku"] for item in self.get_items()]

    def get_autopriced_skus(self) -> list[SKU]:
        return [item["sku"] for item in self.get_autopriced()]

    def get_autopriced(self) -> list[DatabaseItemData]:
        items = self.get_items()
        return [item for item in items if item.get("autoprice", False) and item["sku"] != "-100;6"]

    def get_item(self, sku: str) -> DatabaseItemData:
        items = self.get_items()

        for item in items.copy():
            if item["sku"] != sku:
                continue

            if "_id" in item:
                del item["_id"]

            return item

        return {}

    def get_stock(self, sku: str) -> Stock:
        data = self.get_item(sku)
        in_stock = data.get("in_stock", 0)
        max_stock = data.get("max_stock", -1)

        return Stock(in_stock=in_stock, max_stock=max_stock)

    def get_in_stock(self, sku: str) -> int:
        return self.get_stock(sku).in_stock

    def get_max_stock(self, sku: str) -> int:
        return self.get_stock(sku).max_stock

    def update_stock(self, stock: dict) -> None:
        all_items = self.get_items()

        for item in all_items:
            sku = item["sku"]

            if sku not in stock:
                continue

            in_stock = stock[sku]

            # in_stock is the same, no need to update
            if in_stock == item.get("in_stock", 0):
                continue

            item["in_stock"] = in_stock
            self.replace_item(item)

        logger.info("Updated stock for all items")

    def add_price(
        self,
        sku: str,
        buy: dict | None = None,
        sell: dict | None = None,
        max_stock: int = 1,
    ) -> None:
        item_data = helpers.sku_to_item_data(sku)
        self.add_item(
            **item_data,
            autoprice=False,
            max_stock=max_stock,
            buy=buy,
            sell=sell,
        )

    def update_autoprice(self, data: DatabaseItemData) -> None:
        self.update_price(data["sku"], data["buy"], data["sell"])

    def delete_items(self) -> None:
        key = self.get_item("5021;6")

        if "_id" in key:
            del key["_id"]

        self.delete_all_items()
        self.add_item(**key)

    def add_item(
        self,
        sku: SKU,
        color: str,
        image: str,
        name: str,
        autoprice: bool = True,
        in_stock: int = 0,
        max_stock: int = -1,
        buy: dict | None = None,
        sell: dict | None = None,
    ) -> None:
        if is_metal(sku):
            logger.warning(f"Cannot add metal {sku} to database")
            return

        if sku in self.get_skus():
            logger.warning(f"{sku} already exists in database")
            return

        if in_stock < 0:
            logger.warning(f"{in_stock} cannot be less than zero")
            return

        if max_stock == 0:
            logger.warning(f"{max_stock} cannot be zero")
            return

        document = {
            "sku": sku,
            "name": name,
            "buy": buy or {},
            "sell": sell or {},
            "autoprice": autoprice,
            "in_stock": in_stock,
            "max_stock": max_stock,
            "color": color,
            "image": image,
        }

        self.insert_or_replace_item(document)
        logger.info("Added %s to database", sku)

    def replace_item(self, item: dict) -> None:
        self.insert_or_replace_item(item)

    def update_price(
        self,
        sku: str,
        buy: dict,
        sell: dict,
        override_autoprice: bool | None = None,
        override_max_stock: int | None = None,
    ) -> None:
        data = self.get_item(sku)

        if not data:
            msg = f"{sku} does not exist in database!"
            raise SKUNotFound(msg)

        autoprice = data["autoprice"]
        max_stock = data["max_stock"]

        if override_autoprice is not None:
            autoprice = override_autoprice

        if override_max_stock is not None:
            max_stock = override_max_stock

        data["buy"] = buy
        data["sell"] = sell
        data["autoprice"] = autoprice
        data["max_stock"] = max_stock
        data["timestamp"] = datetime.now(TIMEZONE)

        self.replace_item({"sku": sku}, data)
        logger.info("Updated price for %s", sku)

    def insert_or_replace_item(self, item: DatabaseItemData) -> None:
        raise NotImplementedError

    def delete_all_items(self) -> None:
        raise NotImplementedError

    def delete_item(self, sku: SKU) -> None:
        raise NotImplementedError

    def get_items(self) -> list[DatabaseItemData]:
        raise NotImplementedError

    def insert_trade(self, data: dict) -> None:
        raise NotImplementedError

    def get_trades_sorted(self) -> list[dict]:
        raise NotImplementedError
