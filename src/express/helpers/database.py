# Copyright (c) 2026 offish

from express.types import SKU, DatabaseItemData


def filter_items(
    item_list: list[DatabaseItemData], autoprice: bool = True
) -> dict[SKU, DatabaseItemData]:
    return {item["sku"]: item for item in item_list if item.get("autoprice", False) == autoprice}
