# Copyright (c) 2026 offish

import asyncio
import atexit
from datetime import datetime
from typing import TYPE_CHECKING, Any

import steam
from tf2_utils import to_scrap

from express import helpers
from express.databases import get_database_provider
from express.logger import get_logger
from express.managers.api_manager import APIManager
from express.managers.arbitrage_manager import ArbitrageManager
from express.managers.chat_manager import ChatManager
from express.managers.copy_trade_manager import CopyTradeManager
from express.managers.discord_manager import DiscordManager
from express.managers.inventory_manager import InventoryManager
from express.managers.listing_manager import ListingManager
from express.managers.pricing_manager import PricingManager
from express.managers.trade_manager import TradeManager
from express.options import Options
from express.utils import TIMEZONE

if TYPE_CHECKING:
    from express.managers.base_manager import BaseManager

logger = get_logger()


class Express(steam.Client):
    def __init__(self, options: Options) -> None:
        self.started_at = datetime.now(TIMEZONE)

        self.options = options
        self.are_prices_updated = False
        self.pending_offer_users = set()
        self.processed_offers = {}
        self.is_bot_ready = False

        # managers
        self.copy_trade_manager = None
        self.inventory_manager = None
        self.arbitrage_manager = None
        self.listing_manager = None
        self.pricing_manager = None
        self.discord_manager = None
        self.trade_manager = None
        self.chat_manager = None
        self.api_manager = None

        client_options = options.general.client_options or {}

        super().__init__(
            app=steam.TF2,
            state=steam.PersonaState.LookingToTrade,
            language=steam.Language.English,
            **client_options,
        )

        self.database = get_database_provider(
            options.general.database_provider,
            options.username,
        )

    async def setup(self) -> None:
        # option attributes
        self.owners = helpers.get_owners(self.options)
        self.blacklist = helpers.get_blacklist(self.options)

        # set managers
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

        # add additional managers based on options
        self.append_additional_managers()

        for manager in self.managers:
            await manager.setup()

        # delete listings on exit and disconnect from websocket
        atexit.register(self.cleanup)

        # set inventory
        await self.inventory_manager.fetch_our_inventory()

        # get inventory stock and update database
        stock = self.inventory_manager.get_stock()
        self.database.update_stock(stock)

        # bot is now ready (other events can fire)
        self.is_bot_ready = True

        # we dont want to listen for price updates when copy trading
        if not self.options.copy_trade.enable:
            asyncio.create_task(self.pricing_manager.provider.listen())

        # start managers
        for manager in self.managers:
            if self.should_start_task(manager.name):
                asyncio.create_task(manager.run())

    def should_start_task(self, name: str) -> bool:
        if name == "trademanager" and not self.options.offers.cancel_sent:
            return False

        return not (name == "arbitragemanager" and not self.options.arbitrage.look_for_deals)

    def append_additional_managers(self) -> None:
        if self.options.backpack_tf.enable:
            self.listing_manager = ListingManager(self)
            self.managers.append(self.listing_manager)

        if self.options.discord.enable:
            self.discord_manager = DiscordManager(self)
            self.managers.append(self.discord_manager)

        if self.options.arbitrage.enable:
            self.arbitrage_manager = ArbitrageManager(self)
            self.managers.append(self.arbitrage_manager)

        if self.options.copy_trade.enable:
            self.copy_trade_manager = CopyTradeManager(self)
            self.managers.append(self.copy_trade_manager)

    async def bot_is_ready(self) -> None:
        while not self.is_bot_ready:
            await asyncio.sleep(1)

    async def bot_is_ready_and_prices_updated(self) -> None:
        await self.bot_is_ready()

        while not self.are_prices_updated:
            await asyncio.sleep(1)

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

        await self.bot_is_ready_and_prices_updated()
        msg = message.content.lower()
        logger.info("%s sent: %s", message.author.name, msg)

        await self.chat_manager.process_message(message, msg)

    async def on_invite(self, invite: steam.Invite) -> None:
        if not isinstance(invite, steam.UserInvite):
            return

        if not self.options.friends.accept_friends:
            logger.info("Ignoring friend invite from %s", invite.author.name)
            return

        # accept the friend invite
        await invite.accept()

    async def on_trade(self, trade: steam.TradeOffer) -> None:
        if trade.is_our_offer():
            return

        await self.bot_is_ready_and_prices_updated()
        offer_data = await self.trade_manager.process_offer(trade)

        if not offer_data:
            return

        self.add_offer_data(trade.id, offer_data)

    async def on_trade_update(self, _: Any, trade: steam.TradeOffer) -> None:
        await self.bot_is_ready()

        offer_id = str(trade.id)
        offer_data = self.processed_offers.get(offer_id, {})

        await self.trade_manager.process_offer_state(trade, offer_data)

        if offer_id in self.processed_offers:
            del self.processed_offers[offer_id]

    def get_key_price(self, intent: str) -> int:
        item = self.database.get_item("5021;6")
        metal = item[intent]["metal"]
        return to_scrap(metal)

    def add_offer_data(self, offer_id: int | str, offer_data: dict) -> None:
        self.processed_offers[str(offer_id)] = offer_data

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

    @property
    def steam_id(self) -> str:
        return str(self.user.id64)
