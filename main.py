# Copyright (c) 2026-2027 offish

import logging
import sys

from express.config import get_config
from express.express import Express
from express.logger import get_logger
from express.options import check_options, get_options
from express.utils import (
    ExpressFileFormatter,
    ExpressFormatter,
    check_new_version,
    create_and_get_log_file,
)

logger = get_logger()

log_file = create_and_get_log_file()
stream_handler = logging.StreamHandler(sys.stdout)
file_handler = logging.FileHandler(log_file, encoding="utf-8")

logging.getLogger("steam").setLevel(logging.WARNING)
logging.getLogger("pymongo").setLevel(logging.INFO)
logging.getLogger("websockets").setLevel(logging.INFO)
logging.basicConfig(level=logging.DEBUG, handlers=[stream_handler, file_handler])

# only want to see info and above in console
stream_handler.setLevel(logging.INFO)
stream_handler.setFormatter(ExpressFormatter())

# want to have everything in the log file
file_handler.setLevel(logging.DEBUG)
file_handler.setFormatter(ExpressFileFormatter())


def main() -> None:
    config = get_config()
    username = config["username"]
    options = get_options(username)
    check_options(options)

    if options.check_updates:
        check_new_version()

    express = Express(options)
    express.start(**config)


if __name__ == "__main__":
    logger.info("Starting tf2-express...")
    main()
