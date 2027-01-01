# Copyright (c) 2026 offish

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

import aiohttp
import backpack_tf
import steam
import steampie
import tf2_data
import tf2_sku
import tf2_utils

import express
from express.logger import get_logger

logger = get_logger()

TIMEZONE = datetime.now().astimezone().tzinfo
PROJECT_DIRECTORY = Path(__file__).parent.parent.parent


async def get_version(
    session: aiohttp.ClientSession,
    user: str,
    repository: str,
    path: str,
    branch: str = "master",
) -> str:
    url = f"https://raw.githubusercontent.com/{user}/{repository}/{branch}/src/{path}/__init__.py"

    async with session.get(url) as resp:
        resp.raise_for_status()
        data = await resp.text()

    version_index = data.index("__version__")
    start_quotation_mark = data.index('"', version_index) + 1
    end_quotation_mark = data.index('"', start_quotation_mark)

    return data[start_quotation_mark:end_quotation_mark]


def get_local_versions() -> dict[str, str]:
    return {
        "tf2_express_version": express.__version__,
        "tf2_data_version": tf2_data.__version__,
        "tf2_sku_version": tf2_sku.__version__,
        "tf2_utils_version": tf2_utils.__version__,
        "backpack_tf_version": backpack_tf.__version__,
        "steampie_version": steampie.__version__,
        "steam_py_version": steam.__version__,
    }


async def get_current_versions() -> dict[str, str]:
    session = aiohttp.ClientSession()
    versions = {
        # "tf2_express_version": await get_version(session, "offish", "tf2-express", "express"),
        "tf2_data_version": await get_version(session, "offish", "tf2-data", "tf2_data"),
        "tf2_sku_version": await get_version(session, "offish", "tf2-sku", "tf2_sku"),
        "tf2_utils_version": await get_version(session, "offish", "tf2-utils", "tf2_utils"),
        "backpack_tf_version": await get_version(session, "offish", "backpack-tf", "backpack_tf"),
        "steampie_version": await get_version(session, "offish", "steampie", "steampie"),
    }
    await session.close()
    return versions


async def check_new_versions() -> None:
    logger.info("Checking for updates...")

    local_versions = get_local_versions()
    current_versions = await get_current_versions()
    is_outdated = False

    for key in local_versions:
        if key not in current_versions:
            continue

        current_version = local_versions[key]
        new_version = current_versions[key]

        if current_version != new_version:
            is_outdated = True
            name = key.replace("_version", "").replace("_", "-")

            logger.warning("%s has a new version. You should probably upgrade.", name)
            logger.warning("v%s is available (current: v%s)", new_version, current_version)

    if not is_outdated:
        logger.info("All packages are up to date!")


def create_and_get_log_file() -> Path:
    current_date = datetime.now(TIMEZONE).today().strftime("%Y-%m-%d")
    file_path = PROJECT_DIRECTORY / f"logs/express-{current_date}.log"

    if not file_path.exists():
        file_path.parent.mkdir(exist_ok=True)
        file_path.touch()

    return file_path


def read_json_file(path: str | Path) -> Any:
    if not isinstance(path, Path):
        path = Path(path)

    content = path.read_text(encoding="utf-8")
    return json.loads(content)


def get_and_read_json_file(filename: str, must_exist: bool = True) -> dict:
    path = PROJECT_DIRECTORY / filename

    if not path.exists() and not must_exist:
        logger.info("File %s does not exist, using default...", filename)
        return {}

    if not path.exists() and must_exist:
        msg = f"No file found at path: {path}"
        raise FileNotFoundError(msg)

    return read_json_file(path)


class ExpressFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        _format = "tf2-express | %(asctime)s - [%(levelname)s]: %(message)s"

        formats = {
            logger.DEBUG: _format,
            logger.INFO: _format,
            logger.WARNING: _format,
            logger.ERROR: _format + "(%(filename)s:%(lineno)d)",
            logger.CRITICAL: _format + "(%(filename)s:%(lineno)d)",
        }
        log_fmt = formats.get(record.levelno)
        formatter = logging.Formatter(log_fmt, datefmt="%H:%M:%S")
        return formatter.format(record)


class ExpressFileFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        _format = "%(filename)s %(asctime)s - [%(levelname)s]: %(message)s"
        formats = {
            logger.DEBUG: _format,
            logger.INFO: _format,
            logger.WARNING: _format,
            logger.ERROR: _format + "(%(filename)s:%(lineno)d)",
            logger.CRITICAL: _format + "(%(filename)s:%(lineno)d)",
        }

        log_fmt = formats.get(record.levelno)
        formatter = logging.Formatter(log_fmt, datefmt="%d/%m/%Y %H:%M:%S")
        return formatter.format(record)
