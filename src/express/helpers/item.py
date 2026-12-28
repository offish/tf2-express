# Copyright (c) 2026 offish

from steampie import Item

from express.types import PricedItem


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


def is_same_item(a: Item, b: Item) -> bool:
    return str(a["instanceid"]) == str(b["instanceid"]) and str(a["classid"]) == str(b["classid"])
