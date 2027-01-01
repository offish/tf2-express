# Copyright (c) 2026-2027 offish

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any, Literal, TypedDict

from steampie import Item as BaseItem

type SKU = str
type Intent = Literal["buy", "sell"]


class ValueDict(TypedDict):
    keys: int
    metal: int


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
    metal: int


@dataclass
class Stock:
    in_stock: int
    max_stock: int


class TradeAction(StrEnum):
    IGNORE = "ignore"
    COUNTER = "counter"
    ACCEPT = "accept"
    DECLINE = "decline"
    CANCEL = "cancel"


class TradeReason(StrEnum):
    IS_OWNER = "User is owner"
    IS_BLACKLISTED = "User is blacklisted"
    IS_BANNED = "User is banned on Backpack.TF"
    HAS_TRADE_HOLD = "User has a trade hold"
    IS_DONATION = "User is donating"
    IS_GIVING_ITEMS = "User is only giving items"
    IS_TAKING_ITEMS = "User is only taking items"
    EXCEED_MAX_STOCK = "Trade would exceed our max stock"
    HAS_UNPRICED_ITEMS = "Trade contains unpriced items on our side"
    IS_EQUAL = "Trade is fair"
    IS_OVERPAYING = "Trade is overpay"
    IS_UNDERPAYING = "Trade is underpay"
    IS_STALE = "Trade is stale"
    INTERNAL_ERROR = "Something went wrong"


@dataclass
class TradeDecision:
    action: TradeAction
    reason: TradeReason
    data: dict[str, Any]
