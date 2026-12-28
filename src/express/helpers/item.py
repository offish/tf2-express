# Copyright (c) 2026 offish

import re

from steampie import Item as BaseItem
from tf2_utils import sku_to_color
from tf2_utils.instances import schema

from express.types import SKU, ItemData, PricedItem


def filter_skus(item_list: list[ItemData]) -> list[SKU]:
    return [item["sku"] for item in item_list]


def get_unique_skus(skus: list[SKU]) -> list[SKU]:
    return list(set(skus))


def is_sku_in_inventory(sku: SKU, inventory: list[ItemData]) -> bool:
    return any(item["sku"] == sku for item in inventory)


def has_buy_and_sell_price(data: PricedItem) -> bool:
    buy = data.get("buy")
    sell = data.get("sell")

    if not buy or not sell:
        return False

    if not isinstance(buy, dict) or not isinstance(sell, dict):
        return False

    for price in [buy, sell]:
        if not any(key in price for key in ["keys", "metal"]):
            return False

        keys = price.get("keys") or 0
        metal = price.get("metal") or 0.0

        if not (isinstance(keys, int) and keys >= 0):
            return False

        if not (isinstance(metal, (int, float)) and metal >= 0):
            return False

    return True


def has_correct_price_format(data: PricedItem) -> bool:
    if not isinstance(data, dict):
        return False

    if not all(key in data for key in ("sku", "buy", "sell")):
        return False

    return has_buy_and_sell_price(data)


def has_invalid_price_format(data: PricedItem) -> bool:
    return not has_correct_price_format(data)


def is_same_item(a: BaseItem, b: BaseItem) -> bool:
    return str(a["instanceid"]) == str(b["instanceid"]) and str(a["classid"]) == str(b["classid"])


def normalize_item_name(name: str) -> str:
    name = name.lower()
    name = re.sub(r"[^\w\s]", "", name)
    return re.sub(r"\s+", "_", name)


def sku_to_item_data(sku: SKU) -> dict[str, str]:
    name = schema.sku_to_name(sku)
    color = sku_to_color(sku)
    image = schema.sku_to_image_url(sku)

    return {"sku": sku, "name": name, "image": image, "color": color}
