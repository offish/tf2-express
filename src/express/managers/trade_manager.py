# Copyright (c) 2026-2027 offish

import asyncio
from datetime import datetime
from typing import Any

import steam
from tf2_utils import (
    CurrencyExchange,
    get_steam_id_from_trade_url,
    get_token_from_trade_url,
    is_pure,
    to_refined,
    to_scrap,
)

from express import helpers
from express.logger import get_logger
from express.managers.base_manager import BaseManager
from express.types import BaseItem, TradeAction, TradeDecision, TradeReason
from express.utils import TIMEZONE

logger = get_logger()


class TradeManager(BaseManager):
    def is_owner(self, steam_id: str | int) -> bool:
        return str(steam_id) in self.client.owners

    def is_blacklisted(self, steam_id: str | int) -> bool:
        return str(steam_id) in self.client.blacklist

    def _exceeds_max_stock(self, their_items: list[BaseItem]) -> bool:
        count = helpers.get_item_counts(their_items, self.options.offers.enable_craft_hats)

        for sku, amount in count.items():
            if is_pure(sku) or amount == 0:
                continue

            stock = self.database.get_stock(sku)

            if not helpers.has_max_stock(stock):
                continue

            if stock.in_stock + amount > stock.max_stock:
                return True

        return False

    async def _get_selected_items(
        self,
        intent: str,
        items: list[str],
        item_type: str,
        selected_inventory: list[dict],
        scrap_value: int | None = None,
    ) -> tuple[bool, list[dict], int] | None:
        swapped_intent = helpers.swap_intent(intent)
        key_scrap_price = self.pricing_manager.get_key_scrap_price(swapped_intent)
        all_skus = self.database.get_skus()

        item_list = items.copy()
        selected_items = []
        total_scrap_value = 0

        logger.debug(f"{key_scrap_price=} with {swapped_intent=} ({scrap_value=})")

        selected_inventory.reverse()

        for item in selected_inventory:
            if len(item_list) == 0:
                logger.debug("Found all items for offer")
                break

            asset_id = item["assetid"]

            if int(asset_id) == 0:
                logger.warning(f"Item {item} has no asset id, skipping")
                continue

            item_identifier = item["sku"] if item_type == "sku" else asset_id

            if item_identifier not in item_list:
                continue

            sku = self._get_sku(item)
            logger.debug(f"{item_identifier=} as {sku=} {asset_id=}")

            if not scrap_value and sku not in all_skus:
                logger.warning(f"We are not banking {sku}!")
                return None

            if not scrap_value and not self.database.has_price(sku):
                logger.warning(f"Item {sku} does not have a price")
                return None

            scrap = 0

            if scrap_value:
                scrap = scrap_value
            else:
                keys, metal = self.database.get_price(sku, intent)
                scrap = key_scrap_price * keys + to_scrap(metal)

            logger.debug(f"{sku=} has {intent} {scrap=}")

            total_scrap_value += scrap
            selected_items.append(item)
            item_list.remove(item_identifier)

        logger.debug(f"{len(selected_items)=} {len(items)=}")

        if len(selected_items) != len(items):
            logger.warning("Not all items were found")
            return None

        return (selected_items, total_scrap_value)

    async def _get_offer_items(
        self,
        intent: str,
        items: list[str],
        item_type: str,
        their_inventory: list[dict],
        our_inventory: list[dict],
        scrap_value: int | None = None,
    ) -> tuple[list[dict], list[dict]] | None:
        swapped_intent = helpers.swap_intent(intent)
        selected_inventory = their_inventory if intent == "buy" else our_inventory

        data = await self._get_selected_items(
            intent,
            items,
            item_type,
            selected_inventory,
            scrap_value,
        )

        if data is None:
            return None

        items_selected, total_scrap_price = data

        if intent == "buy":
            their_items = items_selected
            our_items = []
        else:
            our_items = items_selected
            their_items = []

        key_scrap_price = self.pricing_manager.get_key_scrap_price(swapped_intent)
        currencies = CurrencyExchange(
            their_inventory,
            our_inventory,
            intent,
            total_scrap_price,
            key_scrap_price,
        )
        currencies.calculate()

        if not currencies.is_possible:
            logger.warning("Currencies does not add up for trade")
            return None

        their_metal, our_metal = currencies.get_currencies()
        logger.debug(f"currencies adds up {len(their_metal)=} {len(our_metal)=}")
        their_items += their_metal
        our_items += our_metal

        return (their_items, our_items)

    async def _create_offer(
        self,
        partner: steam.User,
        items: list[str],
        item_type: str,
        intent: str,
        token: str | None = None,
        message: str | None = None,
        scrap_value: int | None = None,
    ) -> tuple[steam.TradeOffer, dict[str, Any]] | None:
        partner_steam_id = str(partner.id64)
        offer_data = {}

        our_inventory = self.inventory_manager.get_our_inventory()
        their_inventory = await self.inventory_manager.fetch_their_inventory(
            partner_steam_id,
        )
        data = await self._get_offer_items(
            intent,
            items,
            item_type,
            their_inventory,
            our_inventory,
            scrap_value,
        )

        if data is None:
            logger.warning("Error, could not get items for offer")
            return None

        their_items, our_items = data
        logger.debug(f"{len(their_items)=} {len(our_items)=}")
        is_adding_up, their_value, our_value = self._item_values_adds_up(
            their_items,
            our_items,
            intent,
            scrap_value,
        )

        if not is_adding_up:
            logger.warning("Error, values in offer did not add up!")
            return None

        logger.debug(f"Value for trade was equal {their_value=} {our_value=}")

        offer_data["their_value"] = their_value
        offer_data["our_value"] = our_value

        # TODO(offish): pick items another way
        our_items = [
            item_data_to_item_object(self.client._state, self.client.user, item)
            for item in our_items
        ]
        their_items = [
            item_data_to_item_object(self.client._state, partner, item) for item in their_items
        ]

        if message is None:
            message = self.options.messages.send_offer

        return (
            steam.TradeOffer(
                message=message,
                token=token,
                sending=our_items,
                receiving=their_items,
            ),
            offer_data,
        )

    async def counter_offer(
        self, trade: steam.TradeOffer, our_items: list[BaseItem], their_items: list[BaseItem]
    ) -> None:
        our_non_pure_skus = helpers.get_non_pure_skus(our_items)
        their_non_pure_skus = helpers.get_non_pure_skus(their_items)
        intent = "sell"

        if not our_non_pure_skus and not their_non_pure_skus:
            logger.info("No non-pure items to counter offer, declining...")
            await helpers.decline(trade)
            return

        if our_non_pure_skus and their_non_pure_skus:
            logger.info(
                "Both sides have non-pure items, cannot counter offer, declining...",
            )
            await helpers.decline(trade)
            return

        if their_non_pure_skus:
            intent = "buy"

        if our_non_pure_skus:
            intent = "sell"

        skus = our_non_pure_skus + their_non_pure_skus

        logger.info(f"Counter offering {skus} to {trade.user.name}...")
        data = await self._create_offer(
            trade.user,
            skus,
            "sku",
            intent,
            message=self.options.messages.counter_offer,
        )

        if data is None:
            logger.warning("Counter offer could not be created")
            return

        offer, offer_data = data
        await trade.counter(offer)
        self.client.add_offer_data(offer.id, offer_data)

    async def _get_trade_decision(self, trade: steam.TradeOffer) -> TradeDecision:  # noqa: C901, PLR0912
        action = TradeAction.DECLINE
        reason = TradeReason.INTERNAL_ERROR

        their_items_count, our_items_count = len(trade.receiving), len(trade.sending)
        their_items, our_items = helpers.get_offer_items(trade)

        # we can ignore unpriced items on their side
        their_value = self.pricing_manager.get_items_value("buy", their_items)
        our_value = self.pricing_manager.get_items_value("sell", our_items)
        has_unpriced_items = our_value == -1

        data = {
            "their_items": their_items,
            "their_value": their_value,
            "our_items": our_items,
            "our_value": our_value,
        }

        logger.info("Processing offer #%s from %s...", trade.id, trade.user.name)
        logger.info("Offer contains %s items", their_items_count + our_items_count)

        if self.is_owner(trade.user.id64):
            action = TradeAction.ACCEPT
            reason = TradeReason.IS_OWNER

        elif self.is_blacklisted(trade.user.id64):
            action = TradeAction.DECLINE
            reason = TradeReason.IS_BLACKLISTED

        elif await self.listing_manager.is_backpack_tf_banned(trade.user.id64):
            action = TradeAction.DECLINE
            reason = TradeReason.IS_BANNED

        elif await helpers.has_trade_hold(trade.user, trade.token):
            action = TradeAction.IGNORE
            reason = TradeReason.HAS_TRADE_HOLD

            if self.options.offers.decline_trade_hold:
                action = TradeAction.DECLINE

        elif trade.is_gift():
            action = TradeAction.COUNTER
            reason = TradeReason.IS_GIVING_ITEMS

        elif helpers.is_only_taking_items(their_items_count, our_items_count):
            action = TradeAction.COUNTER
            reason = TradeReason.IS_TAKING_ITEMS

        elif self._exceeds_max_stock(their_items):
            action = TradeAction.IGNORE
            reason = TradeReason.EXCEED_MAX_STOCK

        elif has_unpriced_items:
            action = TradeAction.IGNORE
            reason = TradeReason.HAS_UNPRICED_ITEMS

        elif their_value == 0 and our_value == 0:
            action = TradeAction.IGNORE
            reason = TradeReason.INTERNAL_ERROR

        elif their_value == our_value:
            action = TradeAction.ACCEPT
            reason = TradeReason.IS_EQUAL

        elif their_value > our_value:
            action = TradeAction.ACCEPT
            reason = TradeReason.IS_OVERPAYING

        elif their_value < our_value:
            action = TradeAction.DECLINE
            reason = TradeReason.IS_UNDERPAYING

            if self.options.offers.counter_wrong_values:
                action = TradeAction.COUNTER

        return TradeDecision(action, reason, data)

    async def _process_trade_decision(
        self, trade: steam.TradeOffer, decision: TradeDecision
    ) -> None:
        action = decision.action
        reason = decision.reason
        data = decision.data

        their_value, our_value = data["their_value"], data["our_value"]
        their_items, our_items = data["their_items"], data["our_items"]
        difference = their_value - our_value

        logger.info("Offer summary:")
        logger.info("\tTheir value: %s ref", to_refined(their_value))
        logger.info("\tOur value: %s ref", to_refined(our_value))
        logger.info("\tDifference: %s ref", to_refined(difference))
        logger.info("Going to %s offer, because: %s", action.lower(), reason)

        match action:
            case TradeAction.ACCEPT:
                await helpers.accept(trade)
            case TradeAction.DECLINE:
                await helpers.decline(trade)
            case TradeAction.COUNTER:
                await self.counter_offer(trade, our_items, their_items)

        self.client.add_offer_data(trade.id, data)

    async def process_offer(self, trade: steam.TradeOffer) -> None:
        decision = await self._get_trade_decision(trade)
        await self._process_trade_decision(trade, decision)

    async def send_offer(
        self,
        partner: steam.User,
        intent: str,
        items: list[str],
        item_type: str,
        token: str | None = None,
        scrap_value: int | None = None,
    ) -> int:
        assert intent in ["buy", "sell"]
        assert item_type in ["sku", "asset_id"]

        logger.debug(
            f"Sending offer to {partner.name} {intent=} {items=} {item_type=}",
        )
        steam_id = str(partner.id64)

        if self.client.is_blacklisted(steam_id):
            logger.info("User is blacklisted, not sending offer")
            return 0

        if await self.listing_manager.is_backpack_tf_banned(steam_id):
            logger.info("User is banned on Backpack.TF, not sending offer")
            return 0

        await self.client.bot_is_ready_and_prices_updated()
        data = await self._create_offer(
            partner,
            items,
            item_type,
            intent,
            token=token,
            scrap_value=scrap_value,
        )

        if data is None:
            return 0

        offer, offer_data = data
        logger.info(f"Sending offer to {partner.name}...")

        try:
            await partner.send(trade=offer)
        except steam.errors.HTTPException:
            logger.warning(f"There was an error while sending offer to {partner.name}")
            return 0

        self.client.add_offer_data(offer.id, offer_data)
        logger.info(f"Sent offer for {items} to {partner.name}")

        return offer.id

    async def send_offer_by_trade_url(
        self,
        trade_url: str,
        intent: str,
        items: list[str],
        item_type: str,
        scrap_value: int | None = None,
    ) -> int:
        steam_id = get_steam_id_from_trade_url(trade_url)
        token = get_token_from_trade_url(trade_url)
        partner = await self.client.fetch_user(int(steam_id))

        if not partner:
            logger.warning(f"Could not find user {steam_id}")
            return -1

        logger.debug(f"{partner.name} {intent=} has {steam_id=} {token=}")

        return await self.send_offer(
            partner,
            intent,
            items,
            item_type,
            token,
            scrap_value,
        )

    async def process_offer_state(self, trade: steam.TradeOffer, data: dict[str, Any]) -> None:
        state_name = trade.state.name.lower()
        logger.info("Offer #%s with %s was %s", trade.id, trade.user.name, state_name)

        if trade.user.id64 in self.client.pending_offer_users:
            self.client.pending_offer_users.remove(trade.user.id64)

        if self.options.discord.enable:
            await self.discord_manager.send_offer_state(trade)

        if trade.state != steam.TradeOfferState.Accepted:
            return

        data.update(
            {
                "offer_id": trade.id,
                "partner_id": trade.user.id64,
                "partner_name": trade.user.name,
                "message": trade.message,
                "their_items": data["their_items"],
                "our_items": data["our_items"],
                "key_prices": self.pricing_manager.get_key_prices(),
                "timestamp": datetime.now(TIMEZONE),
            }
        )

        self.database.insert_trade(data)

        await self.inventory_manager.fetch_our_inventory()
        self.inventory_manager.set_inventory_changed()

        logger.info("Inventory was updated")

    async def _process_stale_offer(self, trade: steam.TradeOffer) -> None:
        if not trade.is_our_offer() or not helpers.is_offer_active(trade):
            return

        if not helpers.is_offer_stale(trade, self.options.offers.cancel_sent_after_seconds):
            logger.debug("Offer #%s is not stale", trade.id)
            return

        logger.info("Offer #%s is stale", trade.id)
        await helpers.cancel(trade)

    async def run(self) -> None:
        while True:
            logger.debug("Processing stale offers...")

            for trade in self.client.trades:
                await self._process_stale_offer(trade)

            await asyncio.sleep(15)
