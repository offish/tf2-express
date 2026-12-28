# Copyright (c) 2026 offish

import json
from pathlib import Path

from express.databases.base_database import BaseDatabase
from express.types import SKU, DatabaseItemData
from express.utils import PROJECT_DIRECTORY


class JSON(BaseDatabase):
    def setup(self) -> None:
        self.data_dir = PROJECT_DIRECTORY / "files" / self.username
        self.data_dir.mkdir(parents=True, exist_ok=True)

        self.items_file = self.data_dir / "items.json"
        self.trades_file = self.data_dir / "trades.json"

        self._init_file(self.items_file, {})
        self._init_file(self.trades_file, [])

        # bot needs key price to work
        if self.get_item("5021;6") is None:
            self._add_mann_co_supply_crate_key()

    def _init_file(self, path: Path, default_data: dict | list) -> None:
        if not path.exists():
            self._write_json(path, default_data)

    def _read_json(self, path: Path) -> dict | list:
        content = path.read_text(encoding="utf-8")
        return json.loads(content)

    def _write_json(self, path: Path, data: dict | list) -> None:
        dump = json.dumps(data, indent=2, ensure_ascii=False)
        path.write_text(dump, encoding="utf-8")

    def _insert_or_replace_item(self, item: DatabaseItemData) -> None:
        items = self._read_json(self.items_file)
        items[item["sku"]] = item

        self._write_json(self.items_file, items)

    def _delete_item(self, sku: SKU) -> None:
        items = self.get_items()

        if sku in items:
            del items[sku]

        self._write_json(self.items_file, items)

    def _delete_all_items(self) -> None:
        self._write_json(self.items_file, {})

    def _get_items(self) -> list[DatabaseItemData]:
        data = self._read_json(self.items_file)
        return [item for _, item in data.items()]

    def _insert_trade(self, trade: dict) -> None:
        trades = self._read_json(self.trades_file)
        trades.append(trade)
        self._write_json(self.trades_file, trades)

    def _get_trades_sorted(self) -> list[dict]:
        return self._read_json(self.trades_file)
