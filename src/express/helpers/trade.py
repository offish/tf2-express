# Copyright (c) 2026 offish

import asyncio
from collections.abc import Callable

from steam import HTTPException, TradeOffer

from express.logger import get_logger

logger = get_logger()


def is_only_taking_items(their_items_amount: int, our_items_amount: int) -> bool:
    return their_items_amount == 0 and our_items_amount > 0


def is_two_sided_offer(their_items_amount: int, our_items_amount: int) -> bool:
    return their_items_amount > 0 and our_items_amount > 0


def is_offer_active(trade: TradeOffer) -> bool:
    try:
        trade._check_active()  # noqa: SLF001
    except ValueError:
        return False

    return True


async def retry_action(
    trade: TradeOffer,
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
        except HTTPException as e:
            logger.debug("Error %s: %s", action_name.lower(), e)
            await asyncio.sleep(2**i)

    logger.warning(
        "Failed when %s offer #%s after %s attempts",
        action_name.lower(),
        trade.id,
        max_tries,
    )
    return None
