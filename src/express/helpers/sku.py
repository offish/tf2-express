# Copyright (c) 2026 offish

from tf2_utils import Item, sku_to_color
from tf2_utils.instances import schema

from express.databases import DatabaseProvider
from express.options import Options
from express.types import SKU, ItemData


def get_item_or_craft_hat_sku(
    item: list[ItemData], database: DatabaseProvider, options: Options
) -> SKU:
    sku = item["sku"]

    # if item does not have a price, but is a craft hat
    # use the craft hat sku instead
    if (
        not database.has_price(sku)
        and options.offers.enable_craft_hats
        and Item(item).is_craft_hat()
    ):
        sku = "-100;6"

    return sku


def filter_skus(item_list: list[ItemData]) -> list[SKU]:
    return [item["sku"] for item in item_list]


def get_unique_skus(skus: list[SKU]) -> list[SKU]:
    return list(set(skus))


def is_sku_in_inventory(sku: SKU, inventory: list[ItemData]) -> bool:
    return any(item["sku"] == sku for item in inventory)


def sku_to_item_data(sku: SKU) -> dict[str, str]:
    name = schema.sku_to_name(sku)
    color = sku_to_color(sku)
    image = schema.sku_to_image_url(sku)

    return {"sku": sku, "name": name, "image": image, "color": color}
