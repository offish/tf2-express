# Copyright (c) 2026-2027 offish

import asyncio
import atexit
from datetime import datetime
from typing import TYPE_CHECKING, Any

import aiohttp
import steam
from tf2_utils import to_scrap

from express import helpers
from express.databases import get_database_provider
from express.logger import get_logger
from express.managers import (
    APIManager,
    ChatManager,
    DiscordManager,
    InventoryManager,
    ListingManager,
    PricingManager,
    TradeManager,
)
from express.options import Options
from express.utils import TIMEZONE

if TYPE_CHECKING:
    from express.managers.base_manager import BaseManager

logger = get_logger()


class Express(steam.Client):
    def __init__(self, options: Options) -> None:
        self.started_at = datetime.now(TIMEZONE)

        self.options = options
        self.pending_offer_users = set()
        self.processed_offers = {}

        # events
        self.event_bot_ready = asyncio.Event()
        self.event_prices_set = asyncio.Event()

        # tasks
        self.task_managers: dict[str, asyncio.Task] = {}

        # managers
        self.api_manager = None
        self.chat_manager = None
        self.discord_manager = None
        self.inventory_manager = None
        self.listing_manager = None
        self.pricing_manager = None
        self.trade_manager = None

        client_options = options.general.client_options or {}

        super().__init__(
            app=steam.TF2,
            state=steam.PersonaState.LookingToTrade,
            language=steam.Language.English,
            **client_options,
        )

        self.database = get_database_provider(options.general.database_provider, options.username)

    async def setup(self) -> None:
        self.setup_attributes()
        self.setup_managers()

        await self.setup_managers_async()
        await self.setup_inventory()

        self.event_bot_ready.set()
        self.start_managers_tasks()

    def setup_attributes(self) -> None:
        self.owners = helpers.get_owners(self.options)
        self.blacklist = helpers.get_blacklist(self.options)
        self.session = aiohttp.ClientSession()

    def setup_managers(self) -> None:
        self.inventory_manager = InventoryManager(self)
        self.pricing_manager = PricingManager(self)
        self.trade_manager = TradeManager(self)
        self.chat_manager = ChatManager(self)
        self.api_manager = APIManager(self)

        self.managers: list[BaseManager] = [
            self.inventory_manager,
            self.pricing_manager,
            self.trade_manager,
            self.chat_manager,
            self.api_manager,
        ]

        if self.options.backpack_tf.enable:
            self.listing_manager = ListingManager(self)
            self.managers.append(self.listing_manager)

        if self.options.discord.enable:
            self.discord_manager = DiscordManager(self)
            self.managers.append(self.discord_manager)

    async def setup_managers_async(self) -> None:
        for manager in self.managers:
            await manager.setup()

        # delete listings on exit and disconnect from websocket
        atexit.register(self.cleanup)

    async def setup_inventory(self) -> None:
        await self.inventory_manager.fetch_our_inventory()

        # get inventory stock and update database
        stock = self.inventory_manager.get_stock()
        self.database.update_stock(stock)

    def start_managers_tasks(self) -> None:
        self.task_price_listen = asyncio.create_task(self.pricing_manager.provider.listen())

        for manager in self.managers:
            if not self.options.offers.cancel_sent and manager.name == "trademanager":
                continue

            self.task_managers[manager.name] = asyncio.create_task(manager.run())

    async def bot_is_ready(self) -> None:
        await self.event_bot_ready.wait()
        await self.event_prices_set.wait()

    async def on_ready(self) -> None:
        logger.info("Logged into Steam as %s", self.username)

        await self.join_groups()
        await self.setup()

    async def on_message(self, message: steam.Message) -> None:
        # dont process messages if chat is disabled
        if not self.options.friends.enable_chat:
            return

        # ignore our own messages
        if message.author == self.user:
            return

        # ignore trade offer messages
        if "tradeoffer" in message.content:
            return

        await self.bot_is_ready()
        msg = message.content.lower()
        logger.info("%s sent: %s", message.author.name, msg)

        await self.chat_manager.process_message(message, msg)

    async def on_invite(self, invite: steam.Invite) -> None:
        if not isinstance(invite, steam.UserInvite):
            return

        if not self.options.friends.accept_friends:
            logger.info("Ignoring friend invite from %s", invite.author.name)
            return

        await invite.accept()

    async def on_trade(self, trade: steam.TradeOffer) -> None:
        if trade.is_our_offer():
            return

        await self.bot_is_ready()
        await self.trade_manager.process_offer(trade)

    async def on_trade_update(self, _: Any, trade: steam.TradeOffer) -> None:
        await self.event_bot_ready.wait()

        if trade.state == steam.TradeOfferState.Active:
            return

        offer_id = str(trade.id)
        offer_data = self.processed_offers.get(offer_id, {})

        await self.trade_manager.process_offer_state(trade, offer_data)
        self.delete_offer_data(offer_id)

    def get_key_price(self, intent: str) -> int:
        item = self.database.get_item("5021;6")
        metal = item[intent]["metal"]
        return to_scrap(metal)

    def add_offer_data(self, offer_id: int | str, offer_data: dict) -> None:
        self.processed_offers[str(offer_id)] = offer_data

    def delete_offer_data(self, offer_id: int | str) -> None:
        offer_id = str(offer_id)

        if offer_id in self.processed_offers:
            del self.processed_offers[offer_id]

    async def join_groups(self) -> None:
        groups = self.options.general.groups or []

        for clan_id in [103582791463210863, *groups]:
            if group := await self.fetch_clan(clan_id):
                await group.join()

    def start(
        self,
        username: str,
        password: str,
        identity_secret: str,
        shared_secret: str,
    ) -> None:
        return
        self.run(
            username=username,
            password=password,
            identity_secret=identity_secret,
            shared_secret=shared_secret,
            debug=False,
        )

    def cleanup(self) -> None:
        for manager in self.managers:
            asyncio.run(manager.close())

        asyncio.run(self.session.close())

    @property
    def steam_id(self) -> str:
        return str(self.user.id64)
