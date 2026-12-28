# Copyright (c) 2026 offish

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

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
PROJECT_DIRECTORY = Path(__file__).parent.parent


def get_version(user: str, repository: str, path: str, branch: str = "master") -> str:
    url = f"https://raw.githubusercontent.com/{user}/{repository}/{branch}/{path}/__init__.py"

    r = requests.get(url)
    data = r.text

    version_index = data.index("__version__")
    start_quotation_mark = data.index('"', version_index) + 1
    end_quotation_mark = data.index('"', start_quotation_mark)

    return data[start_quotation_mark:end_quotation_mark]


def get_versions() -> dict[str, str]:
    return {
        "tf2_express_version": express.__version__,
        "tf2_data_version": tf2_data.__version__,
        "tf2_sku_version": tf2_sku.__version__,
        "tf2_utils_version": tf2_utils.__version__,
        "backpack_tf_version": backpack_tf.__version__,
        "steampie_version": steampie.__version__,
        "steam_py_version": steam.__version__,
    }


def get_newest_versions() -> dict[str, str]:
    return {
        "tf2_express_version": get_version("offish", "tf2-express", "express"),
        "tf2_data_version": get_version("offish", "tf2-data", "src/tf2_data"),
        "tf2_sku_version": get_version("offish", "tf2-sku", "src/tf2_sku"),
        "tf2_utils_version": get_version("offish", "tf2-utils", "src/tf2_utils"),
        "backpack_tf_version": get_version("offish", "backpack-tf", "src/backpack_tf"),
        "steampie_version": get_version("offish", "steampie", "src/steampie"),
    }


def check_new_version() -> None:
    logger.info("Checking for updates...")

    current_versions = get_versions()
    newest_versions = get_newest_versions()
    is_outdated = False

    for key in current_versions:
        if key not in newest_versions:
            continue

        current_version = current_versions[key]
        new_version = newest_versions[key]

        if current_version != new_version:
            is_outdated = True
            name = key.replace("_version", "").replace("_", "-")

            logger.warning("%s has a new version. You should probably upgrade.", name)
            logger.warning("v%s is available (v%s)", new_version, current_version)

    if not is_outdated:
        logger.info("All packages are up to date!")


def create_and_get_log_file() -> Path:
    current_date = datetime.now(tz=TIMEZONE).today().strftime("%Y-%m-%d")
    file_path = PROJECT_DIRECTORY / f"logs/express-{current_date}.log"

    if not file_path.exists():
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
