# Copyright (c) 2026 offish

from collections.abc import AsyncGenerator
from typing import Any

import pytest
from aiohttp import ClientSession

from express.options import Options
from express.utils import get_config, get_options, read_json_file

INVENTORY_ITEM = read_json_file("./tests/jsons/inventory_item.json")
RECEIPT_ITEM = read_json_file("./tests/jsons/receipt_item.json")

bot_steam_id = "76561198828172881"  # replace with your own for testing
config = get_config()
username = config["username"]
bot_options = get_options(username)
express = Express(bot_steam_id, bot_options)


@pytest.fixture
def inventory_item_data() -> dict[str, Any]:
    return INVENTORY_ITEM


@pytest.fixture
def receipt_item_data() -> dict[str, Any]:
    return RECEIPT_ITEM


@pytest.fixture
def steam_id() -> str:
    return bot_steam_id


@pytest.fixture
def options() -> Options:
    return bot_options


# @pytest.fixture
# def client() -> Express:
#     return express


@pytest.fixture
async def aiohttp_session() -> AsyncGenerator[ClientSession, Any, None]:
    async with ClientSession() as session:
        yield session
