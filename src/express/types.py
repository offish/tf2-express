# Copyright (c) 2026 offish

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, TypedDict

from steampie import Item as BaseItem

type SKU = str
type Intent = Literal["buy", "sell"]
type ValueDict = dict[Literal["metal", "keys"], int | float]


class ItemData(BaseItem):
    sku: SKU


class PriceDict(TypedDict):
    buy: ValueDict
    sell: ValueDict


class PriceDictWithSKU(PriceDict):
    sku: SKU


class PricedItem(ItemData, PriceDict):
    pass


class DatabaseItemData(TypedDict):
    sku: SKU
    color: str
    image: str
    name: str
    autoprice: bool
    in_stock: int
    max_stock: int
    buy: ValueDict
    sell: ValueDict
    timestamp: datetime


class ExpressConfig(TypedDict):
    username: str
    password: str
    identity_secret: str
    shared_secret: str


class ListingData(TypedDict):
    sku: SKU
    intent: Intent
    currencies: dict
    details: str
    asset_id: int
    listing_variables: dict


@dataclass
class Price:
    keys: int
    metal: float


@dataclass
class Stock:
    in_stock: int
    max_stock: int
