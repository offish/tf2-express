# Copyright (c) 2026 offish
# ruff: noqa: SLF001

from express.managers.listing_manager import ListingManager
from tests.mock.express import Express


async def test_listing_manager(client: Express) -> None:
    listing_manager = ListingManager(client)
    await listing_manager.setup()

    assert not listing_manager._is_ready
    assert await listing_manager.set_user_agent()
