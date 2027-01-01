# Copyright (c) 2026-2027 offish

import discord
from steam import TradeOffer

from express import helpers
from express.logger import get_logger
from express.managers.base_manager import BaseManager

logger = get_logger()


class DiscordManager(BaseManager, discord.Client):
    async def setup(self) -> None:
        intents = discord.Intents.default()
        intents.message_content = True
        owners = self.options.discord.owner_ids or []

        self.token = self.options.discord.token
        self.channel = None
        self.owner_ids = [int(owner) for owner in owners]

        discord.Client.__init__(self, intents=intents, activity=discord.Game(name="tf2-express"))

    def is_owner(self, user_id: int) -> bool:
        return user_id in self.owner_ids

    async def on_ready(self) -> None:
        logger.info("Logged on as %s!", self.user)

    async def on_message(self, message: discord.Message) -> None:
        if message.author == self.user:
            return

        if not self.is_owner(message.author.id):
            return

        logger.info("Message from %s: %s", message.author, message.content)
        # TODO(offish): add discord commands
        await message.channel.send("Invalid command")

    async def send_offer_state(self, trade: TradeOffer) -> None:
        their_items, our_items = helpers.get_offer_items(trade)
        del their_items, our_items

        if not self.channel:
            channel_id = self.options.discord.channel_id
            self.channel = self.get_channel(channel_id)

        # TODO(offish): add pretty embeds
        message = f"Trade offer #{trade.id} changed state to {trade.state.name}."
        await self.channel.send(message)

    async def run(self) -> None:
        await self.start(self.token)

    async def close(self) -> None:
        await discord.Client.close(self)
