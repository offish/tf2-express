# Copyright (c) 2026 offish

from tf2_sku import is_pure
from tf2_utils import Item, get_sku

from express.databases import DatabaseProvider
from express.options import Options
from express.types import ItemData


def has_enough_stock(intent: str, in_stock: int) -> bool:
    return in_stock > 0 if intent == "sell" else True


def surpasses_max_stock(intent: str, in_stock: int, max_stock: int) -> bool:
    if intent == "sell":
        return False

    return max_stock != -1 and in_stock >= max_stock


def items_surpasses_max_stock(
    their_items: list[ItemData], database: DatabaseProvider, options: Options
) -> bool:
    in_offer = {"-100;6": 0}

    for i in their_items:
        item = Item(i)
        sku = get_sku(item)

        if item.is_craft_hat() and options.offers.enable_craft_hats:
            in_offer["-100;6"] += 1

        if sku not in in_offer:
            in_offer[sku] = 1
            continue

        in_offer[sku] += 1

    for sku, amount in in_offer.items():
        # no max stock for pure items
        if not amount or is_pure(sku):
            continue

        # stock is updated every time a trade is completed
        in_stock, max_stock = database.get_stock(sku)

        # item does not have max_stock
        if max_stock == -1:
            continue

        if in_stock + amount > max_stock:
            return True

    return False
