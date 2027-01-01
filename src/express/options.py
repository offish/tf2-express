# Copyright (c) 2026-2027 offish

from dataclasses import dataclass
from typing import Any

from express.exceptions import APIKeyError, BackpackTFTokenError, OptionsError
from express.utils import get_and_read_json_file


@dataclass
class GeneralOptions:
    price_provider: str = "pricedb"
    database_provider: str = "sqlite"
    check_updates: bool = True
    groups: list[int] | None = None
    owners: list[str] | None = None  # list of owner steam id64
    blacklist: list[str] | None = None  # list of blacklisted steam id64
    client_options: dict | None = None  # client options for steam.py


@dataclass
class Messages:
    send_offer: str = ""
    counter_offer: str = ""


@dataclass
class BackpackTFOptions:
    enable: bool = False
    access_token: str = ""
    api_key: str = ""
    user_agent: str = "Listing goin' up!"
    check_bans: bool = False
    use_item_name: bool = True  # false for sku instead


@dataclass
class InventoryOptions:
    provider: str = "steamcommunity"  # steamsupply, expressload, etc.
    api_key: str = ""  # api key for the inventory provider
    retries: int = 5


@dataclass
class OffersOptions:
    process_offers: bool = True  # handle incoming offers
    enable_craft_hats: bool = False  # enable random craft hats
    accept_donations: bool = False
    counter_wrong_values: bool = False  # counter offers with wrong values
    decline_trade_hold: bool = True
    cancel_sent: bool = False  # cancel offers sent by us after some time
    cancel_sent_after_seconds: int = 300  # auto cancel has to be enabled
    save_trades: bool = True  # save trade offers in database


@dataclass
class FriendsOptions:
    accept_friends: bool = False  # auto accept friend requests
    enable_chat: bool = False  # wheter to process chats


@dataclass
class DiscordOptions:
    enable: bool = False
    token: str = ""
    channel_id: str = ""
    owner_ids: list[str] | None = None


@dataclass
class Options:
    username: str
    general: GeneralOptions
    messages: Messages
    backpack_tf: BackpackTFOptions
    inventory: InventoryOptions
    offers: OffersOptions
    discord: DiscordOptions
    friends: FriendsOptions


def get_option(options: dict, cls: Any) -> Any | None:
    annotations = cls.__annotations__
    name = cls.__name__

    for key, value in options.items():
        if key not in annotations:
            msg = f'Option "{key}" does not exist in {name}'
            raise OptionsError(msg)

        current_type = str(type(value))
        correct_type = annotations[key]
        is_list = "list" in str(current_type)

        if isinstance(value, list) and is_list:
            continue

        if "list" in str(correct_type) or is_list or not isinstance(value, correct_type):
            msg = f'Option "{key}" in {name} is not a {correct_type}'
            raise OptionsError(msg)

    return cls(**options)


def has_valid_options(options: dict, pairs: dict[str, Any]) -> tuple[bool, list[str]]:
    errors = [f'Option "{option}" does not exist' for option in options if option not in pairs]
    return len(errors) == 0, errors


def get_options(username: str) -> Options:
    options = get_and_read_json_file("options.json", must_exist=False)
    messages = get_and_read_json_file("messages.json", must_exist=False)
    options_dict = {}
    pairs = {
        "general": GeneralOptions,
        "backpack_tf": BackpackTFOptions,
        "offers": OffersOptions,
        "inventory": InventoryOptions,
        "friends": FriendsOptions,
        "discord": DiscordOptions,
    }
    valid_options, errors = has_valid_options(options, pairs)

    if not valid_options:
        msg = ", ".join(errors)
        raise OptionsError(msg)

    for key, value in pairs.items():
        options_dict[key] = get_option(options.get(key, {}), value)

    return Options(username=username, messages=Messages(**messages), **options_dict)


def check_options(options: Options) -> None:
    if options.backpack_tf.enable and not options.backpack_tf.access_token:
        msg = "Backpack.TF Access Token is required for listing"
        raise BackpackTFTokenError(msg)

    if options.backpack_tf.check_bans and not options.backpack_tf.api_key:
        msg = "Backpack.TF API key is needed for ban checks"
        raise APIKeyError(msg)

    if options.discord.enable and not options.discord.owner_ids:
        msg = "Discord Bot must have at least 1 owner"
        raise OptionsError(msg)

    if options.discord.enable and not options.discord.token:
        msg = "Discord Bot Token is required"
        raise OptionsError(msg)

    if options.discord.enable and not options.discord.channel_id:
        msg = "Discord Channel ID is required"
        raise OptionsError(msg)
