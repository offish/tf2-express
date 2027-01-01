# Copyright (c) 2026-2027 offish

import re
from collections.abc import Sequence
from typing import Any

import steam.trade
from steampie import Item as BaseItem
from tf2_sku import is_metal, is_pure
from tf2_utils import Item, get_metal, get_sku, sku_to_color
from tf2_utils.instances import schema

from express.types import SKU, Intent, ItemData, PricedItem, Stock


def get_skus(items: Sequence[ItemData]) -> list[SKU]:
    return [item["sku"] for item in items]


def get_unique_skus(skus: list[SKU]) -> list[SKU]:
    return list(set(skus))


def get_non_pure_skus(items: Sequence[ItemData]) -> list[SKU]:
    return [i["sku"] for i in items if not is_pure(i["sku"])]


def sku_in_array(sku: SKU, items: Sequence[ItemData]) -> bool:
    return any(item["sku"] == sku for item in items)


def get_count(sku: SKU, items: Sequence[ItemData]) -> int:
    return len(i for i in items if i["sku"] == sku)


def get_keys_in_inventory(inventory: Sequence[ItemData]) -> int:
    return get_count("5021;6", inventory)


def get_refined_in_inventory(inventory: Sequence[ItemData]) -> int:
    return get_count("5002;6", inventory)


def get_reclaimed_in_inventory(inventory: Sequence[ItemData]) -> int:
    return get_count("5001;6", inventory)


def get_scrap_in_inventory(inventory: Sequence[ItemData]) -> int:
    return get_count("5000;6", inventory)


def get_metal_value(items: Sequence[ItemData]) -> int:
    metal = 0

    for item in items:
        sku = item["sku"]

        if is_metal(sku):
            metal += get_metal(sku)

    return metal


def get_item_counts(
    items: Sequence[BaseItem | ItemData], count_craft_hats: bool = False
) -> dict[SKU, int]:
    count = {"-100;6": 0}

    for item_data in items:
        item = Item(item_data)
        sku = getattr(item_data, "sku", None)

        if sku is None:
            sku = get_sku(item_data)

        if count_craft_hats and item.is_craft_hat():
            count["-100;6"] += 1

        if sku not in count:
            count[sku] = 1
        else:
            count[sku] += 1

    return count


def has_enough_stock(intent: Intent, in_stock: int) -> bool:
    return in_stock > 0 if intent == "sell" else True


def has_max_stock(stock: Stock) -> bool:
    return stock.max_stock != -1


def exceeds_max_stock(intent: Intent, stock: Stock) -> bool:
    if intent == "sell":
        return False

    return has_max_stock(stock) and stock.in_stock >= stock.max_stock


def has_buy_and_sell_price(data: PricedItem) -> bool:
    buy = data.get("buy")
    sell = data.get("sell")

    if not buy or not sell:
        return False

    if not isinstance(buy, dict) or not isinstance(sell, dict):
        return False

    for price in [buy, sell]:
        if not any(key in price for key in ("keys", "metal")):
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


def item_object_to_item_data(item: steam.trade.Item) -> dict[str, Any]:
    return item.to_dict() | {
        "appid": int(item._app_id),  # noqa: SLF001
        "classid": item.class_id,
        "instanceid": item.instance_id,
        "tradable": item._is_tradable,  # noqa: SLF001
        "actions": [{"link": i.link, "name": i.name} for i in item.actions],
        "name": item.name,
        "market_hash_name": item.market_hash_name,
        "type": item.type,
        "marketable": item._is_marketable,  # noqa: SLF001
        "descriptions": [
            {
                "type": i.type,
                "value": i.value,
                "color": i.color,
                "label": i.label,
            }
            for i in item.descriptions
        ],
        "tags": [
            {
                "category": i.category,
                "internal_name": i.internal_name,
                "localized_category_name": i.localized_category_name,
                "localized_tag_name": i.localized_tag_name,
                "color": i.color,
            }
            for i in item.tags
        ],
    }


def get_offer_items(trade: steam.TradeOffer) -> tuple[list[BaseItem], list[BaseItem]]:
    their_items = [item_object_to_item_data(i) for i in trade.receiving]
    our_items = [item_object_to_item_data(i) for i in trade.sending]
    return their_items, our_items
