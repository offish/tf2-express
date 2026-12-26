# Copyright (c) 2026 offish

from typing import Literal, TypedDict

from steampie import Item as BaseItem

type SKU = str
type Intent = Literal["buy", "sell"]
type ValueDict = dict[Literal["metal", "keys"], int | float]


class Item(BaseItem):
    sku: SKU


class PricedItem(Item):
    buy: ValueDict
    sell: ValueDict


class ExpressConfig(TypedDict):
    username: str
    password: str
    identity_secret: str
    shared_secret: str
