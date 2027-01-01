# Copyright (c) 2026-2027 offish

import asyncio
from collections.abc import Callable
from datetime import datetime

import steam

from express.logger import get_logger
from express.utils import TIMEZONE

logger = get_logger()


async def has_trade_hold(user: steam.User, token: str) -> bool:
    return await user.escrow(token) is not None


def is_only_taking_items(their_items_amount: int, our_items_amount: int) -> bool:
    return their_items_amount == 0 and our_items_amount > 0


def is_two_sided_offer(their_items_amount: int, our_items_amount: int) -> bool:
    return their_items_amount > 0 and our_items_amount > 0


def is_offer_active(trade: steam.TradeOffer) -> bool:
    try:
        trade._check_active()  # noqa: SLF001
    except ValueError:
        return False

    return True


def is_offer_stale(trade: steam.TradeOffer, seconds_limit: int) -> bool:
    if trade.updated_at is None:
        return False

    duration = datetime.now(TIMEZONE) - trade.updated_at
    return duration.total_seconds() >= seconds_limit


async def retry_action(
    trade: steam.TradeOffer,
    action_name: str,
    action_func: Callable,
    max_tries: int = 5,
) -> None:
    logger.info("%s offer #%s...", action_name.capitalize(), trade.id)

    for i in range(max_tries):
        try:
            return await action_func()
        except ValueError as e:
            logger.debug("Error %s: %s", action_name.lower(), e)
            return None
        except steam.HTTPException as e:
            logger.debug("Error %s: %s", action_name.lower(), e)
            await asyncio.sleep(2**i)

    logger.warning(
        "Failed when %s offer #%s after %s attempts",
        action_name.lower(),
        trade.id,
        max_tries,
    )
    return None


async def accept(trade: steam.TradeOffer) -> None:
    await retry_action(trade, "accepting", trade.accept)


async def decline(trade: steam.TradeOffer) -> None:
    await retry_action(trade, "declining", trade.decline)


async def cancel(trade: steam.TradeOffer) -> None:
    await retry_action(trade, "cancelling", trade.cancel)
