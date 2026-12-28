# Copyright (c) 2026 offish

import json
import sqlite3
from threading import Lock

from express.databases.base_database import BaseDatabase
from express.logger import get_logger
from express.types import SKU, DatabaseItemData
from express.utils import PROJECT_DIRECTORY

logger = get_logger()


class SQLite(BaseDatabase):
    def setup(self) -> None:
        path = PROJECT_DIRECTORY / "files" / f"{self.username}.db"

        self._lock = Lock()
        self.conn = sqlite3.connect(path, check_same_thread=False)

        with self._lock, self.conn:
            self.conn.execute(
                "CREATE TABLE IF NOT EXISTS items (sku TEXT PRIMARY KEY, data TEXT NOT NULL)"
            )
            self.conn.execute(
                "CREATE TABLE IF NOT EXISTS trades "
                "(id INTEGER PRIMARY KEY AUTOINCREMENT, data TEXT NOT NULL)"
            )

        # bot needs key price to work
        if self.get_item("5021;6") is None:
            self._add_mann_co_supply_crate_key()

    def _insert_or_replace_item(self, item: DatabaseItemData) -> None:
        with self._lock, self.conn:
            self.conn.execute(
                "INSERT INTO items (sku, data) VALUES (?, ?) "
                "ON CONFLICT(sku) DO UPDATE SET data = excluded.data",
                (item["sku"], json.dumps(item)),
            )

    def _delete_item(self, sku: SKU) -> None:
        with self._lock, self.conn:
            self.conn.execute("DELETE FROM items WHERE sku = ?", (sku,))

    def _delete_all_items(self) -> None:
        with self._lock, self.conn:
            self.conn.execute("DELETE FROM items")

    def _get_items(self) -> list[DatabaseItemData]:
        with self._lock:
            rows = self.conn.execute("SELECT data FROM items").fetchall()

        return [json.loads(data) for (data,) in rows]

    def _insert_trade(self, trade: dict) -> None:
        with self._lock, self.conn:
            self.conn.execute("INSERT INTO trades (data) VALUES (?)", (json.dumps(trade),))

    def _get_trades_sorted(self) -> list[dict]:
        with self._lock:
            rows = self.conn.execute(
                "SELECT data FROM trades ORDER BY json_extract(data, '$.timestamp') DESC"
            ).fetchall()

        return [json.loads(data) for (data,) in rows]
