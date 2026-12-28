# Copyright (c) 2026 offish

from backpack_tf import Listing
from tf2_utils import sku_to_defindex, sku_to_quality

from express.types import SKU, Intent, ListingData


def get_listing_key(intent: Intent, sku: SKU) -> str:
    return f"{intent}_{sku}"


def get_matching_listing(listing_data: ListingData, listings: list[Listing]) -> Listing | None:
    for listing in listings:
        if listing.status != "active":
            continue

        if listing.intent != listing_data["intent"]:
            continue

        sku = listing_data["sku"]
        defindex = listing.item.get("defindex")
        quality_id = listing.item.get("quality", {}).get("id")

        if defindex != sku_to_defindex(sku):
            continue

        if quality_id != sku_to_quality(sku):
            continue

        return listing

    return None
