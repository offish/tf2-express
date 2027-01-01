# Copyright (c) 2026-2027 offish

import asyncio

from express.config import get_config
from express.express import Express
from express.logger import get_logger
from express.options import check_options, get_options
from express.utils import check_new_versions

logger = get_logger()


async def main() -> None:
    config = get_config()
    username = config["username"]
    options = get_options(username)
    check_options(options)

    if options.general.check_updates:
        await check_new_versions()

    express = Express(options)
    express.start(**config)


if __name__ == "__main__":
    logger.info("Starting tf2-express...")
    asyncio.run(main())
