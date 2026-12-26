# Copyright (c) 2026 offish

import asyncio

from steam import TradeOffer

from express.exceptions import NoArbitrageModuleFound
from express.logger import get_logger
from express.managers.base_manager import BaseManager

try:
    from express.ext.arbitrage import Arbitrage
except ImportError:
    Arbitrage = None

logger = get_logger()


class ArbitrageManager(BaseManager):
    async def setup(self) -> None:
        if not self.options.arbitrage.enable:
            return

        if Arbitrage is None:
            msg = "Arbitrage logic is not public"
            raise NoArbitrageModuleFound(msg)

        self.arbitrage = Arbitrage(self)
        await self.arbitrage.setup()

    def is_arbitrage_offer(
        self,
        their_items: list[dict],
        our_items: list[dict],
    ) -> bool:
        return self.arbitrage.is_arbitrage_offer(their_items, our_items)

    async def process_offer(
        self,
        trade: TradeOffer,
        their_items: list[dict],
        our_items: list[dict],
        offer_data: dict,
    ) -> None:
        await self.arbitrage.process_offer(trade, their_items, our_items, offer_data)

    async def after_offer_accepted(
        self,
        their_items: list[dict],
        our_items: list[dict],
    ) -> None:
        await self.arbitrage.after_offer_accepted(their_items, our_items)

    async def run(self) -> None:
        while True:
            logger.info("Looking for arbitrages...")
            await self.arbitrage.find_arbitrages()
            logger.info("Done looking for arbitrages")

            await asyncio.sleep(60)

    async def close(self) -> None:
        await self.arbitrage.close()
