# Copyright (c) 2026-2027 offish

import logging
import sys

LOGGER_NAME = "tf2-express"


def get_logger() -> logging.Logger:
    return logging.getLogger(LOGGER_NAME)


def setup_logger() -> None:
    from express.utils import ExpressFileFormatter, ExpressFormatter, create_and_get_log_file  # noqa: PLC0415

    # info and above in the console
    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setLevel(logging.INFO)
    stream_handler.setFormatter(ExpressFormatter())

    # everything in the log file
    file_handler = logging.FileHandler(create_and_get_log_file(), encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(ExpressFileFormatter())

    logging.basicConfig(level=logging.DEBUG, handlers=[stream_handler, file_handler], force=True)

    logging.getLogger("steam").setLevel(logging.WARNING)
    logging.getLogger("pymongo").setLevel(logging.INFO)
    logging.getLogger("websockets").setLevel(logging.INFO)
