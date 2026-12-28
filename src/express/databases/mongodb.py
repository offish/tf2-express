# Copyright (c) 2026 offish

from os import getenv

from pymongo import DESCENDING, MongoClient

from express.databases.base_database import BaseDatabase
from express.logger import get_logger
from express.types import SKU, DatabaseItemData

logger = get_logger()


class MongoDB(BaseDatabase):
    def setup(self) -> None:
        host = getenv("MONGO_HOST", "localhost")
        client = MongoClient(host, 27017)
        db = client[self.username]

        self.items = db["items"]
        self.trades = db["trades"]

        # bot needs key price to work
        if self.get_item("5021;6") is None:
            self._add_mann_co_supply_crate_key()

    def _insert_or_replace_item(self, item: DatabaseItemData) -> None:
        self.items.replace_one({"sku": item["sku"]}, item, upsert=True)

    def _delete_item(self, sku: SKU) -> None:
        self.items.delete_one({"sku": sku})

    def _delete_all_items(self) -> None:
        self.items.delete_many({})

    def _get_items(self) -> list[DatabaseItemData]:
        return list(self.items.find())

    def _insert_trade(self, trade: dict) -> None:
        self.trades.insert_one(trade)

    def _get_trades_sorted(self) -> list[dict]:
        return list(self.trades.find().sort("timestamp", DESCENDING))
