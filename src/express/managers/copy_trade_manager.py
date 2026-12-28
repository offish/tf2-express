# Copyright (c) 2026 offish

from express.exceptions import NoModuleFoundError
from express.managers.base_manager import BaseManager

try:
    from ext.copy_trade import CopyTrade
except ImportError:
    CopyTrade = None


class CopyTradeManager(BaseManager):
    async def setup(self) -> None:
        if CopyTrade is None:
            msg = "Copy trade code is not public"
            raise NoModuleFoundError(msg)

        self.copy_trade = CopyTrade(self)
        await self.copy_trade.setup()

    async def run(self) -> None:
        raise NotImplementedError
